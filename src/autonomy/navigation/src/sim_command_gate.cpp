// Navigation-specific simulation guard. Final authority belongs to dgbot_safety.
#include <chrono>
#include <cstdint>
#include <cmath>
#include <memory>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>
#include "rclcpp/rclcpp.hpp"
#include "geometry_msgs/msg/twist_stamped.hpp"
#include "geometry_msgs/msg/pose_with_covariance_stamped.hpp"
#include "sensor_msgs/msg/laser_scan.hpp"
#include "std_msgs/msg/bool.hpp"
#include "std_srvs/srv/set_bool.hpp"
#include "lifecycle_msgs/srv/get_state.hpp"
#include "tf2_ros/buffer.h"
#include "tf2_ros/transform_listener.h"

namespace dgbot_navigation
{
class SimCommandGate : public rclcpp::Node
{
public:
  SimCommandGate() : Node("sim_command_gate"), buffer_(get_clock()), listener_(buffer_)
  {
    // Fail closed if accidentally invoked without the explicit simulation profile.
    if (declare_parameter<std::string>("backend", "disabled") != "sim" ||
      !get_parameter("use_sim_time").as_bool())
    {
      throw std::runtime_error("sim_command_gate requires backend=sim and use_sim_time=true");
    }
    scan_topic_ = declare_parameter<std::string>("scan_topic", "/scan/slam");
    command_timeout_ = declare_parameter<double>("command_timeout", 0.25);
    source_timeout_ = declare_parameter<double>("source_timeout", 0.3);
    wall_timeout_ = declare_parameter<double>("wall_timeout", 1.0);
    if (!(command_timeout_ > 0 && source_timeout_ > 0 && wall_timeout_ > 0 &&
      std::isfinite(command_timeout_) && std::isfinite(source_timeout_) && std::isfinite(wall_timeout_))) {
      throw std::runtime_error("Timeouts must be positive");
    }
    output_ = create_publisher<geometry_msgs::msg::TwistStamped>("/cmd_vel/nav", 10);
    ready_ = create_publisher<std_msgs::msg::Bool>(
      "/navigation/ready", rclcpp::QoS(1).reliable().transient_local());
    input_ = create_subscription<geometry_msgs::msg::TwistStamped>(
      "/cmd_vel/nav_candidate", 10, [this](geometry_msgs::msg::TwistStamped::ConstSharedPtr msg) {
        const auto & t = msg->twist;
        command_valid_ = msg->header.frame_id == "base_footprint" &&
          std::isfinite(t.linear.x) && std::isfinite(t.linear.y) &&
          std::isfinite(t.angular.z) && t.linear.z == 0 &&
          t.angular.x == 0 && t.angular.y == 0 &&
          std::hypot(t.linear.x, t.linear.y) <= 0.21 && std::abs(t.angular.z) <= 0.51;
        command_ = *msg;
        command_arrival_ = steady();
      });
    scan_ = create_subscription<sensor_msgs::msg::LaserScan>(
      scan_topic_, rclcpp::SensorDataQoS(), [this](sensor_msgs::msg::LaserScan::ConstSharedPtr msg) {
        scan_valid_ = msg->header.frame_id == "laser_frame" && !msg->ranges.empty() &&
          std::isfinite(msg->angle_increment) && msg->angle_increment > 0 &&
          msg->range_min > 0 && msg->range_max > msg->range_min;
        std::size_t useful = 0;
        for (auto distance : msg->ranges) {
          if ((std::isfinite(distance) && distance >= msg->range_min &&
            distance <= msg->range_max) || (std::isinf(distance) && distance > 0)) {++useful;}
        }
        scan_valid_ = scan_valid_ && useful >= 30;
        scan_stamp_ = rclcpp::Time(msg->header.stamp, RCL_ROS_TIME);
        scan_arrival_ = steady();
      });
    health_ = create_subscription<std_msgs::msg::Bool>(
      "/localization/healthy", rclcpp::QoS(1).reliable().transient_local(),
      [this](std_msgs::msg::Bool::ConstSharedPtr msg) {
        healthy_ = msg->data;
        health_arrival_ = steady();
      });
    pose_ = create_subscription<geometry_msgs::msg::PoseWithCovarianceStamped>(
      "/amcl_pose", rclcpp::QoS(1).reliable().transient_local(),
      [this](geometry_msgs::msg::PoseWithCovarianceStamped::ConstSharedPtr msg) {
        const auto & p = msg->pose.pose;
        const auto & q = p.orientation;
        const auto & c = msg->pose.covariance;
        const double norm = q.x*q.x + q.y*q.y + q.z*q.z + q.w*q.w;
        pose_valid_ = msg->header.frame_id == "map" && std::isfinite(p.position.x) &&
          std::isfinite(p.position.y) && std::isfinite(norm) && std::abs(norm - 1) < 0.01;
        for (auto index : {0, 7, 35}) {
          // AMCL's floating-point covariance can contain roundoff near zero.
          pose_valid_ = pose_valid_ && std::isfinite(c[index]) && c[index] >= -1e-10 && c[index] <= 0.1;
        }
        for (const auto value : c) {pose_valid_ = pose_valid_ && std::isfinite(value);}
        // Principal minors of the symmetric planar (x,y,yaw) covariance.
        const double a = c[0], b = c[1], d = c[7], e = c[5], f = c[11], g = c[35];
        pose_valid_ = pose_valid_ && std::abs(b-c[6]) < 1e-6 &&
          std::abs(e-c[30]) < 1e-6 && std::abs(f-c[31]) < 1e-6 &&
          a*d-b*b >= -1e-10 && a*g-e*e >= -1e-10 && d*g-f*f >= -1e-10 &&
          a*d*g + 2*b*e*f - a*f*f - d*e*e - g*b*b >= -1e-10;
        // AMCL republishes TF with scans, but pose only after sufficient motion.
        // Do not expire a stationary pose; require live scan, EKF and map TF below.
      });
    enable_ = create_service<std_srvs::srv::SetBool>(
      "/navigation/set_enabled", [this](
        const std::shared_ptr<std_srvs::srv::SetBool::Request> req,
        std::shared_ptr<std_srvs::srv::SetBool::Response> res) {
        enabled_ = req->data;
        command_valid_ = false;  // Never reuse a command received before re-enable.
        res->success = true;
        res->message = enabled_ ? "Simulation gate enabled; waiting for fresh inputs" :
          "Simulation gate disabled; publishing zero";
      });
    for (const auto & name : {"map_server", "amcl", "controller_server", "planner_server",
        "behavior_server", "bt_navigator", "waypoint_follower", "velocity_smoother", "collision_monitor"})
    {
      lifecycle_.push_back(create_client<lifecycle_msgs::srv::GetState>(
        std::string("/") + name + "/get_state"));
      active_.push_back(false);
      state_arrival_.push_back(0);
      request_id_.push_back(-1);
      request_wall_.push_back(0);
    }
    lifecycle_timer_ = create_wall_timer(std::chrono::milliseconds(500), [this]() {
        for (std::size_t i = 0; i < lifecycle_.size(); ++i) {
          if (request_id_[i] >= 0) {
            if (steady() - request_wall_[i] <= 1.0) {continue;}
            lifecycle_[i]->remove_pending_request(request_id_[i]);
            request_id_[i] = -1;
            active_[i] = false;
          }
          if (!lifecycle_[i]->service_is_ready()) {active_[i] = false; continue;}
          const auto request = lifecycle_[i]->async_send_request(
            std::make_shared<lifecycle_msgs::srv::GetState::Request>(),
            [this, i](rclcpp::Client<lifecycle_msgs::srv::GetState>::SharedFuture future) {
              active_[i] = future.get()->current_state.id == 3;
              state_arrival_[i] = steady();
              request_id_[i] = -1;
            });
          request_id_[i] = request.request_id;
          request_wall_[i] = steady();
        }
      });
    timer_ = create_wall_timer(std::chrono::milliseconds(50), [this]() {tick();});
    RCLCPP_INFO(get_logger(), "Simulation-only Nav2 guard; dgbot_safety owns /cmd_vel/safe");
  }

private:
  static double steady()
  {
    return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count();
  }
  bool recent(const rclcpp::Time & stamp, double arrival, double limit) const
  {
    const double age = (now() - stamp).seconds();
    return stamp.nanoseconds() > 0 && age >= -0.05 && age <= limit &&
           arrival > 0 && steady() - arrival <= wall_timeout_;
  }
  void tick()
  {
    bool tf_ok = false;
    try {
      // Require both AMCL and EKF transforms, not an old cached combined edge.
      for (const auto & edge : {std::make_pair("map", "odom"),
          std::make_pair("odom", "base_footprint")})
      {
        const auto tf = buffer_.lookupTransform(edge.first, edge.second, tf2::TimePointZero);
        const double age = (now() - rclcpp::Time(tf.header.stamp, RCL_ROS_TIME)).seconds();
        if (age < -0.4 || age > 0.5) {throw std::runtime_error("Stale navigation TF");}
      }
      tf_ok = true;
    } catch (const std::exception &) {tf_ok = false;}
    bool all_active = true;
    for (std::size_t i = 0; i < active_.size(); ++i) {
      all_active = all_active && active_[i] && steady() - state_arrival_[i] < 1.5;
    }
    const bool allowed = enabled_ && all_active && healthy_ && steady() - health_arrival_ <= wall_timeout_ &&
      scan_valid_ && recent(scan_stamp_, scan_arrival_, source_timeout_) && pose_valid_ && tf_ok;
    std_msgs::msg::Bool state;
    state.data = allowed;
    ready_->publish(state);
    geometry_msgs::msg::TwistStamped result;
    result.header.frame_id = "base_footprint";
    result.header.stamp = now();
    if (allowed && command_valid_ && recent(
        rclcpp::Time(command_.header.stamp, RCL_ROS_TIME), command_arrival_, command_timeout_))
    {
      result.twist = command_.twist;
      // Preserve the producer timestamp; do not make an old intention fresh.
      result.header.stamp = command_.header.stamp;
    }
    output_->publish(result);
  }
  std::string scan_topic_;
  double command_timeout_, source_timeout_, wall_timeout_;
  bool enabled_{true}, healthy_{false}, pose_valid_{false}, scan_valid_{false}, command_valid_{false};
  double scan_arrival_{0}, health_arrival_{0}, command_arrival_{0};
  rclcpp::Time scan_stamp_{0, 0, RCL_ROS_TIME};
  geometry_msgs::msg::TwistStamped command_;
  tf2_ros::Buffer buffer_;
  tf2_ros::TransformListener listener_;
  rclcpp::Publisher<geometry_msgs::msg::TwistStamped>::SharedPtr output_;
  rclcpp::Publisher<std_msgs::msg::Bool>::SharedPtr ready_;
  rclcpp::Subscription<geometry_msgs::msg::TwistStamped>::SharedPtr input_;
  rclcpp::Subscription<sensor_msgs::msg::LaserScan>::SharedPtr scan_;
  rclcpp::Subscription<std_msgs::msg::Bool>::SharedPtr health_;
  rclcpp::Subscription<geometry_msgs::msg::PoseWithCovarianceStamped>::SharedPtr pose_;
  rclcpp::Service<std_srvs::srv::SetBool>::SharedPtr enable_;
  rclcpp::TimerBase::SharedPtr timer_;
  rclcpp::TimerBase::SharedPtr lifecycle_timer_;
  std::vector<rclcpp::Client<lifecycle_msgs::srv::GetState>::SharedPtr> lifecycle_;
  std::vector<bool> active_;
  std::vector<double> state_arrival_;
  std::vector<int64_t> request_id_;
  std::vector<double> request_wall_;
};
}  // namespace dgbot_navigation

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  try {rclcpp::spin(std::make_shared<dgbot_navigation::SimCommandGate>());}
  catch (const std::exception & error) {
    RCLCPP_FATAL(rclcpp::get_logger("sim_command_gate"), "%s", error.what());
    rclcpp::shutdown();
    return 1;
  }
  rclcpp::shutdown();
  return 0;
}
