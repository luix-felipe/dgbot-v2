#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <memory>
#include <map>
#include <stdexcept>
#include <string>

#include "diagnostic_msgs/msg/diagnostic_array.hpp"
#include "diagnostic_msgs/msg/diagnostic_status.hpp"
#include "diagnostic_msgs/msg/key_value.hpp"
#include "nav_msgs/msg/odometry.hpp"
#include "rclcpp/rclcpp.hpp"
#include "sensor_msgs/msg/imu.hpp"
#include "std_msgs/msg/bool.hpp"
#include "tf2_msgs/msg/tf_message.hpp"
#include "dgbot_localization/acquisition.hpp"

namespace dgbot_localization
{

// A fresh EKF publication may be prediction-only. Observe its inputs separately;
// this node never publishes motion commands or replaces the safety chain.
// Its health output gates Nav2 and integrated bringup. It neither resets the
// EKF nor grants physical readiness/enable; sensor commissioning is separate.
class LocalizationHealthMonitor : public rclcpp::Node
{
public:
  LocalizationHealthMonitor()
  : Node("localization_health_monitor"), started_(SteadyClock::now())
  {
    const auto odom_topic = declare_parameter("odometry_topic", "/odom/raw");
    const auto imu_topic = declare_parameter("imu_topic", "/imu/data");
    const auto filtered_topic = declare_parameter("filtered_topic", "/odometry/filtered");
    odom_frame_ = declare_parameter("odom_frame", "odom");
    base_frame_ = declare_parameter("base_frame", "base_footprint");
    imu_frame_ = declare_parameter("imu_frame", "imu_link");
    max_age_ = declare_parameter("max_message_age", 0.3);
    max_wall_age_ = declare_parameter("max_wall_age", 1.0);
    future_tolerance_ = declare_parameter("future_tolerance", 0.05);
    startup_grace_ = declare_parameter("startup_grace", 5.0);
    const auto rate = declare_parameter("check_rate_hz", 10.0);
    if (!std::isfinite(rate) || rate <= 0.0 || !std::isfinite(max_age_) || max_age_ <= 0.0 ||
      !std::isfinite(max_wall_age_) || max_wall_age_ <= 0.0 ||
      !std::isfinite(future_tolerance_) || future_tolerance_ < 0.0 ||
      !std::isfinite(startup_grace_) || startup_grace_ < 0.0)
    {
      throw std::invalid_argument("Localization health timing parameters are invalid");
    }
    for (auto & input : inputs_) {
      input.watchdog = std::make_unique<Acquisition>(max_age_, max_wall_age_, future_tolerance_);
    }

    diagnostics_ = create_publisher<diagnostic_msgs::msg::DiagnosticArray>("/diagnostics", 10);
    healthy_ = create_publisher<std_msgs::msg::Bool>(
      "/localization/healthy", rclcpp::QoS(1).reliable().transient_local());
    odom_ = create_subscription<nav_msgs::msg::Odometry>(
      odom_topic, rclcpp::QoS(10).reliable(),
      [this](nav_msgs::msg::Odometry::ConstSharedPtr msg) {
        const bool valid = msg->header.frame_id == odom_frame_ &&
          msg->child_frame_id == base_frame_ &&
          finite_twist(msg->twist.twist) &&
          positive(msg->twist.covariance[0]) && positive(msg->twist.covariance[7]) &&
          std::all_of(msg->twist.covariance.begin(), msg->twist.covariance.end(),
          [](double v) {return std::isfinite(v);});
        record(inputs_[0], msg->header.stamp, valid);
      });
    imu_ = create_subscription<sensor_msgs::msg::Imu>(
      imu_topic, rclcpp::SensorDataQoS(),
      [this](sensor_msgs::msg::Imu::ConstSharedPtr msg) {
        const bool valid = msg->header.frame_id == imu_frame_ &&
          std::isfinite(msg->angular_velocity.x) && std::isfinite(msg->angular_velocity.y) &&
          std::isfinite(msg->angular_velocity.z) &&
          msg->angular_velocity_covariance[0] >= 0.0 &&
          positive(msg->angular_velocity_covariance[8]) &&
          std::all_of(
          msg->angular_velocity_covariance.begin(), msg->angular_velocity_covariance.end(),
          [](double v) {return std::isfinite(v);});
        record(inputs_[1], msg->header.stamp, valid);
      });
    filtered_ = create_subscription<nav_msgs::msg::Odometry>(
      filtered_topic, rclcpp::QoS(10).reliable(),
      [this](nav_msgs::msg::Odometry::ConstSharedPtr msg) {
        const auto & p = msg->pose.pose.position;
        const auto & q = msg->pose.pose.orientation;
        const double norm = q.x * q.x + q.y * q.y + q.z * q.z + q.w * q.w;
        bool valid = msg->header.frame_id == odom_frame_ &&
          msg->child_frame_id == base_frame_ && finite_twist(msg->twist.twist) &&
          std::isfinite(p.x) && std::isfinite(p.y) && std::isfinite(p.z) &&
          std::isfinite(norm) && std::abs(norm - 1.0) < 0.01;
        for (std::size_t row = 0; row < 6; ++row) {
          valid &= msg->pose.covariance[row * 7] >= 0.0 &&
            msg->twist.covariance[row * 7] >= 0.0;
        }
        for (std::size_t i = 0; i < 36; ++i) {
          valid &= std::isfinite(msg->pose.covariance[i]) &&
            std::isfinite(msg->twist.covariance[i]);
        }
        record(inputs_[2], msg->header.stamp, valid);
      });
    tf_ = create_subscription<tf2_msgs::msg::TFMessage>(
      "/tf", rclcpp::QoS(100).reliable(),
      [this](tf2_msgs::msg::TFMessage::ConstSharedPtr msg, const rclcpp::MessageInfo & info) {
        for (const auto & transform : msg->transforms) {
          if (transform.header.frame_id == odom_frame_ && transform.child_frame_id == base_frame_) {
            const auto & gid = info.get_rmw_message_info().publisher_gid;
            const std::string key(reinterpret_cast<const char *>(gid.data), sizeof(gid.data));
            tf_publishers_[key] = SteadyClock::now();
            const auto & t = transform.transform.translation;
            const auto & q = transform.transform.rotation;
            const double norm = q.x*q.x + q.y*q.y + q.z*q.z + q.w*q.w;
            const bool valid = std::isfinite(t.x) && std::isfinite(t.y) && std::isfinite(t.z) &&
              std::isfinite(norm) && std::abs(norm - 1.0) < 0.01;
            record(inputs_[3], transform.header.stamp, valid);
          }
        }
      });
    timer_ = create_wall_timer(
      std::chrono::duration_cast<std::chrono::nanoseconds>(
        std::chrono::duration<double>(1.0 / rate)), [this]() {check();});
  }

private:
  using SteadyClock = std::chrono::steady_clock;
  struct Input
  {
    bool received{false};
    bool valid{false};
    builtin_interfaces::msg::Time stamp;
    SteadyClock::time_point arrival;
    std::unique_ptr<Acquisition> watchdog;
  };

  static bool positive(double value) {return std::isfinite(value) && value > 0.0;}

  static bool finite_twist(const geometry_msgs::msg::Twist & t)
  {
    return std::isfinite(t.linear.x) && std::isfinite(t.linear.y) &&
           std::isfinite(t.linear.z) && std::isfinite(t.angular.x) &&
           std::isfinite(t.angular.y) && std::isfinite(t.angular.z);
  }

  void record(Input & input, const builtin_interfaces::msg::Time & stamp, bool valid)
  {
    const auto wall = SteadyClock::now();
    const auto nanoseconds = stamp.nanosec < 1000000000U ?
      static_cast<std::int64_t>(stamp.sec)*1000000000LL+stamp.nanosec : 0;
    input.watchdog->observe(nanoseconds, now().nanoseconds(),
      std::chrono::duration<double>(wall.time_since_epoch()).count(), valid);
    input.received = true;
    input.valid = valid;
    input.stamp = stamp;
    // A callback carrying cached acquisition must not refresh the watchdog.
    input.arrival = SteadyClock::time_point(std::chrono::duration_cast<SteadyClock::duration>(
      std::chrono::duration<double>(input.watchdog->arrival())));
  }

  static void value(
    diagnostic_msgs::msg::DiagnosticStatus & status,
    const std::string & key, const std::string & text)
  {
    diagnostic_msgs::msg::KeyValue entry;
    entry.key = key;
    entry.value = text;
    status.values.push_back(entry);
  }

  void check()
  {
    const auto stamp = now();
    const auto wall_now = SteadyClock::now();
    const bool grace = std::chrono::duration<double>(wall_now - started_).count() < startup_grace_;
    constexpr std::array<const char *, 4> names = {
      "wheel_odometry", "imu", "ekf_output", "tf_authority"};
    for (auto item = tf_publishers_.begin(); item != tf_publishers_.end(); ) {
      if (std::chrono::duration<double>(wall_now - item->second).count() > max_wall_age_) {
        item = tf_publishers_.erase(item);
      } else {
        ++item;
      }
    }
    diagnostic_msgs::msg::DiagnosticArray report;
    report.header.stamp = stamp;
    bool all_healthy = true;
    for (std::size_t i = 0; i < inputs_.size(); ++i) {
      const auto & input = inputs_[i];
      diagnostic_msgs::msg::DiagnosticStatus status;
      status.name = std::string("dgbot_localization/") + names[i];
      status.hardware_id = "dgbot_localization";
      status.level = diagnostic_msgs::msg::DiagnosticStatus::OK;
      status.message = "Fresh, valid input";
      if (!input.received) {
        status.message = "No messages received";
        status.level = grace ? diagnostic_msgs::msg::DiagnosticStatus::WARN :
          diagnostic_msgs::msg::DiagnosticStatus::ERROR;
        all_healthy = false;
      } else {
        const double age = (stamp - rclcpp::Time(input.watchdog->stamp(), get_clock()->get_clock_type())).seconds();
        const double wall_age = std::chrono::duration<double>(wall_now - input.arrival).count();
        value(status, "message_age_s", std::to_string(age));
        value(status, "wall_age_s", std::to_string(wall_age));
        if (i == 3 && tf_publishers_.size() > 1) {
          status.message = "Multiple odom -> base_footprint TF authorities";
          status.level = diagnostic_msgs::msg::DiagnosticStatus::ERROR;
        } else if (!input.valid) {
          status.message = "Invalid frame, value or covariance";
          status.level = diagnostic_msgs::msg::DiagnosticStatus::ERROR;
        } else if (const auto problem = input.watchdog->problem(stamp.nanoseconds(),
          std::chrono::duration<double>(wall_now.time_since_epoch()).count()); !problem.empty()) {
          status.message = problem;
          status.level = diagnostic_msgs::msg::DiagnosticStatus::ERROR;
        }
        all_healthy &= status.level == diagnostic_msgs::msg::DiagnosticStatus::OK;
      }
      value(status, "received", input.received ? "true" : "false");
      value(status, "valid", input.valid ? "true" : "false");
      // Additive decision evidence only: do not renew acquisition or change
      // health because a recorder is present. Zero count means no accepted data.
      value(status, "received_stamp_ns", std::to_string(
          static_cast<std::int64_t>(input.stamp.sec)*1000000000LL+input.stamp.nanosec));
      value(status, "received_stamp_syntax_valid",
        input.stamp.sec >= 0 && input.stamp.nanosec < 1000000000U ? "true" : "false");
      value(status, "accepted_stamp_ns", std::to_string(input.watchdog->stamp()));
      value(status, "accepted_count", std::to_string(input.watchdog->count()));
      if (i == 3) {
        value(status, "active_publishers", std::to_string(tf_publishers_.size()));
      }
      // Log at the decision point: Bool and DiagnosticArray callbacks can be
      // delivered in either order to observers. Do not change health/recovery.
      const auto signature = std::to_string(status.level) + ":" + status.message;
      if (signature != previous_status_[i] &&
        status.level == diagnostic_msgs::msg::DiagnosticStatus::ERROR)
      {
        RCLCPP_WARN(get_logger(), "%s: %s [ROS now=%.9f received=%d.%09u accepted=%.9f]",
          status.name.c_str(), status.message.c_str(), stamp.seconds(),
          input.stamp.sec, input.stamp.nanosec, input.watchdog->stamp() * 1e-9);
      }
      previous_status_[i] = signature;
      report.status.push_back(status);
    }
    std_msgs::msg::Bool state;
    state.data = all_healthy;
    ++decision_sequence_;
    for (auto & status : report.status) {
      value(status, "decision_sequence", std::to_string(decision_sequence_));
      value(status, "monitor_start_steady_ns", std::to_string(
          std::chrono::duration_cast<std::chrono::nanoseconds>(started_.time_since_epoch()).count()));
      value(status, "decision_ros_ns", std::to_string(stamp.nanoseconds()));
      value(status, "decision_steady_ns", std::to_string(
          std::chrono::duration_cast<std::chrono::nanoseconds>(wall_now.time_since_epoch()).count()));
      value(status, "decision_healthy", all_healthy ? "true" : "false");
    }
    healthy_->publish(state);
    diagnostics_->publish(report);
  }

  std::array<Input, 4> inputs_;
  std::array<std::string, 4> previous_status_;
  std::uint64_t decision_sequence_{};
  std::map<std::string, SteadyClock::time_point> tf_publishers_;
  std::string odom_frame_, base_frame_, imu_frame_;
  double max_age_, max_wall_age_, future_tolerance_, startup_grace_;
  SteadyClock::time_point started_;
  rclcpp::Publisher<diagnostic_msgs::msg::DiagnosticArray>::SharedPtr diagnostics_;
  rclcpp::Publisher<std_msgs::msg::Bool>::SharedPtr healthy_;
  rclcpp::Subscription<nav_msgs::msg::Odometry>::SharedPtr odom_, filtered_;
  rclcpp::Subscription<sensor_msgs::msg::Imu>::SharedPtr imu_;
  rclcpp::Subscription<tf2_msgs::msg::TFMessage>::SharedPtr tf_;
  rclcpp::TimerBase::SharedPtr timer_;
};

}  // namespace dgbot_localization

int main(int argc, char * argv[])
{
  rclcpp::init(argc, argv);
  rclcpp::spin(std::make_shared<dgbot_localization::LocalizationHealthMonitor>());
  rclcpp::shutdown();
  return 0;
}
