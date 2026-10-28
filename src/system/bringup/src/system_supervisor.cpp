#include <algorithm>
#include <chrono>
#include <cmath>
#include <map>
#include <memory>
#include <string>
#include <thread>
#include <vector>

#include "controller_manager_msgs/srv/list_controllers.hpp"
#include "controller_manager_msgs/srv/switch_controller.hpp"
#include "diagnostic_msgs/msg/diagnostic_array.hpp"
#include "nav_msgs/msg/occupancy_grid.hpp"
#include "nav_msgs/msg/odometry.hpp"
#include "rclcpp/rclcpp.hpp"
#include "sensor_msgs/msg/imu.hpp"
#include "sensor_msgs/msg/joint_state.hpp"
#include "sensor_msgs/msg/laser_scan.hpp"
#include "std_msgs/msg/bool.hpp"
#include "std_msgs/msg/string.hpp"
#include "std_srvs/srv/set_bool.hpp"
#include "std_srvs/srv/trigger.hpp"
#include "tf2_msgs/msg/tf_message.hpp"

using Trigger = std_srvs::srv::Trigger;
using SetBool = std_srvs::srv::SetBool;
using ListControllers = controller_manager_msgs::srv::ListControllers;
using SwitchController = controller_manager_msgs::srv::SwitchController;

namespace dgbot_bringup
{
// Operational supervisor for the implemented mock/sim profiles, not a physical
// PLC session/permissive monitor. Readiness or shutdown success is not proof of
// physical stop; adding the synthetic traction plugin does not extend this scope.
class SystemSupervisor : public rclcpp::Node
{
public:
  SystemSupervisor() : Node("system_supervisor")
  {
    mode_ = declare_parameter<std::string>("mode", "base");
    backend_ = declare_parameter<std::string>("backend", "mock");
    auto_arm_ = declare_parameter<bool>("auto_arm", true);
    startup_timeout_ = declare_parameter<double>("startup_timeout", 30.0);
    input_timeout_ = declare_parameter<double>("input_timeout", 1.0);
    shutdown_timeout_ = declare_parameter<double>("shutdown_timeout", 8.0);
    stop_dwell_ = declare_parameter<double>("stop_dwell", 0.30);
    const std::vector<std::string> modes = {"description", "base", "sim", "localization", "slam", "navigation"};
    if (std::find(modes.begin(), modes.end(), mode_) == modes.end() ||
      (backend_ != "mock" && backend_ != "sim") ||
      (mode_ == "description" && backend_ != "mock") ||
      (mode_ != "base" && mode_ != "description" && backend_ != "sim") ||
      get_parameter("use_sim_time").as_bool() != (backend_ == "sim"))
    {
      throw std::runtime_error("Unsupported mode/backend/clock combination");
    }
    for (const auto value : {startup_timeout_, input_timeout_, shutdown_timeout_, stop_dwell_}) {
      if (!std::isfinite(value) || value <= 0) {throw std::runtime_error("Invalid supervisory timeout");}
    }
    controlled_ = mode_ != "description";
    sensors_ = mode_ == "sim" || mode_ == "localization" || mode_ == "slam" || mode_ == "navigation";
    ekf_ = mode_ == "localization" || mode_ == "slam" || mode_ == "navigation";
    map_ = mode_ == "slam" || mode_ == "navigation";
    start_wall_ = wall();

    const auto latched = rclcpp::QoS(1).reliable().transient_local();
    ready_pub_ = create_publisher<std_msgs::msg::Bool>("/system/ready", latched);
    diagnostics_pub_ = create_publisher<diagnostic_msgs::msg::DiagnosticArray>("/system/diagnostics", latched);
    subscriptions_.push_back(create_subscription<std_msgs::msg::String>(
      "/robot_description", latched, [this](std_msgs::msg::String::ConstSharedPtr msg) {
        description_ok_ = msg->data.find("<robot") != std::string::npos;
      }));
    subscriptions_.push_back(create_subscription<sensor_msgs::msg::JointState>(
      "/joint_states", 10, [this](sensor_msgs::msg::JointState::ConstSharedPtr msg) {
        joints_ok_ = true;
        wheel_speed_ = 0.0;
        for (const auto & name : wheels_) {
          auto found = std::find(msg->name.begin(), msg->name.end(), name);
          if (found == msg->name.end()) {joints_ok_ = false; break;}
          const auto index = static_cast<std::size_t>(found - msg->name.begin());
          if (controlled_) {
            if (index >= msg->velocity.size() || !std::isfinite(msg->velocity[index])) {
              joints_ok_ = false; break;
            }
            wheel_speed_ = std::max(wheel_speed_, std::abs(msg->velocity[index]));
          }
        }
        joints_wall_ = wall();
      }));
    subscriptions_.push_back(create_subscription<tf2_msgs::msg::TFMessage>(
      "/tf", 100, [this](tf2_msgs::msg::TFMessage::ConstSharedPtr msg, const rclcpp::MessageInfo & info) {
        const auto & gid = info.get_rmw_message_info().publisher_gid;
        std::string authority(reinterpret_cast<const char *>(gid.data), RMW_GID_STORAGE_SIZE);
        for (const auto & tf : msg->transforms) {
          const auto edge = tf.header.frame_id + "->" + tf.child_frame_id;
          if (edge == "odom->base_footprint" || edge == "map->odom") {
            authorities_[edge][authority] = wall();
          }
        }
      }));
    if (controlled_) {
      subscriptions_.push_back(create_subscription<nav_msgs::msg::Odometry>(
        "/odom/raw", 10, [this](nav_msgs::msg::Odometry::ConstSharedPtr msg) {
          const auto & t = msg->twist.twist;
          odom_speed_ = std::max(std::hypot(t.linear.x, t.linear.y), std::abs(t.angular.z));
          odom_ok_ = msg->header.frame_id == "odom" && msg->child_frame_id == "base_footprint" &&
            std::isfinite(odom_speed_);
          odom_wall_ = wall();
        }));
      subscriptions_.push_back(create_subscription<diagnostic_msgs::msg::DiagnosticArray>(
        "/safety/status", 10, [this](diagnostic_msgs::msg::DiagnosticArray::ConstSharedPtr msg) {
          for (const auto & status : msg->status) {
            if (status.name != "dgbot_safety/command_authority") {continue;}
            safety_ok_ = status.level != diagnostic_msgs::msg::DiagnosticStatus::ERROR;
            safety_reason_ = status.message;
            for (const auto & item : status.values) {
              if (item.key == "enabled") {safety_enabled_ = item.value == "true";}
            }
            safety_wall_ = wall();
          }
        }));
      safety_client_ = create_client<SetBool>("/safety/set_enabled");
      nav_client_ = create_client<SetBool>("/navigation/set_enabled");
      list_client_ = create_client<ListControllers>("/controller_manager/list_controllers");
      switch_client_ = create_client<SwitchController>("/controller_manager/switch_controller");
      controller_timer_ = create_wall_timer(std::chrono::milliseconds(250), [this]() {poll_controllers();});
    }
    if (sensors_) {
      // Baseline simulation checks use content/frame and steady arrival age.
      // They do not establish physical acquisition freshness/calibration; the
      // planned sensor bench requires its own quality and timestamp validation.
      subscriptions_.push_back(create_subscription<sensor_msgs::msg::LaserScan>(
        "/scan", rclcpp::SensorDataQoS(), [this](sensor_msgs::msg::LaserScan::ConstSharedPtr msg) {
          scan_ok_ = msg->header.frame_id == "laser_frame" && !msg->ranges.empty();
          scan_wall_ = wall();
        }));
      subscriptions_.push_back(create_subscription<sensor_msgs::msg::Imu>(
        "/imu/data", rclcpp::SensorDataQoS(), [this](sensor_msgs::msg::Imu::ConstSharedPtr msg) {
          imu_ok_ = msg->header.frame_id == "imu_link" && std::isfinite(msg->angular_velocity.z);
          imu_wall_ = wall();
        }));
    }
    if (ekf_) {
      subscriptions_.push_back(create_subscription<std_msgs::msg::Bool>(
        "/localization/healthy", latched, [this](std_msgs::msg::Bool::ConstSharedPtr msg) {
          localization_ok_ = msg->data; localization_wall_ = wall();
        }));
    }
    if (map_) {
      subscriptions_.push_back(create_subscription<nav_msgs::msg::OccupancyGrid>(
        "/map", latched, [this](nav_msgs::msg::OccupancyGrid::ConstSharedPtr msg) {
          map_ok_ = msg->header.frame_id == "map" && !msg->data.empty();
        }));
    }
    if (mode_ == "navigation") {
      subscriptions_.push_back(create_subscription<std_msgs::msg::Bool>(
        "/navigation/ready", latched, [this](std_msgs::msg::Bool::ConstSharedPtr msg) {
          navigation_ok_ = msg->data; navigation_wall_ = wall();
        }));
    }
    health_service_ = create_service<Trigger>("/system/health", [this](
        const Trigger::Request::SharedPtr, Trigger::Response::SharedPtr response) {
        response->success = ready_; response->message = state_ + ": " + reason_;
      });
    arm_service_ = create_service<Trigger>("/system/arm", [this](
        const Trigger::Request::SharedPtr, Trigger::Response::SharedPtr response) {
        const auto problem = readiness_problem();
        response->success = !stopping_ && problem.empty();
        response->message = response->success ? "Arm requested; fresh command required" :
          "Cannot arm: " + (stopping_ ? std::string("stopping") : problem);
        if (response->success) {arm_requested_ = true;}
      });
    shutdown_service_ = create_service<Trigger>("/system/shutdown", [this](
        const Trigger::Request::SharedPtr, Trigger::Response::SharedPtr response) {
        response->success = true;
        response->message = "Coordinated shutdown accepted; observe /system/diagnostics";
        if (!stopping_) {
          stopping_ = true; armed_ = false; stop_start_ = wall(); state_ = "stopping";
          disabled_ack_ = false;
          reason_ = "disable_navigation_and_safety";
          if (controlled_ && nav_client_->service_is_ready()) {
            auto request = std::make_shared<SetBool::Request>(); request->data = false;
            nav_client_->async_send_request(request);
          }
        }
      });
    timer_ = create_wall_timer(std::chrono::milliseconds(100), [this]() {tick();});
    RCLCPP_INFO(get_logger(), "STARTING mode=%s backend=%s", mode_.c_str(), backend_.c_str());
  }

  bool done() const {return done_;}
  int exit_code() const {return exit_code_;}

private:
  static double wall()
  {
    return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count();
  }
  bool fresh(double value) const {return value > 0 && wall() - value < input_timeout_;}
  bool single_authority(const std::string & edge) const
  {
    auto found = authorities_.find(edge);
    if (found == authorities_.end()) {return false;}
    return std::count_if(found->second.begin(), found->second.end(),
      [this](const auto & pair) {return fresh(pair.second);}) == 1;
  }
  std::string readiness_problem() const
  {
    if (!description_ok_ || count_publishers("/robot_description") != 1) {return "robot_description_authority";}
    if (!joints_ok_ || !fresh(joints_wall_) || count_publishers("/joint_states") != 1) {return "joint_states";}
    if (!controlled_) {return "";}
    if (backend_ == "sim" && (now().nanoseconds() <= 0 || count_publishers("/clock") != 1)) {return "clock";}
    if (!safety_ok_) {return "safety:" + safety_reason_;}
    if (!fresh(safety_wall_)) {return "safety:status_stale";}
    if (count_publishers("/cmd_vel/safe") != 1) {return "safety:authority";}
    if (!fresh(controllers_wall_) || controller_state("mecanum_drive_controller") != "active" ||
      controller_state("joint_state_broadcaster") != "active") {return "controllers";}
    if (!odom_ok_ || !fresh(odom_wall_) || count_publishers("/odom/raw") != 1) {return "odom_raw";}
    if (!single_authority("odom->base_footprint")) {return "odom_tf_authority";}
    if (sensors_ && (!scan_ok_ || !fresh(scan_wall_) || !imu_ok_ || !fresh(imu_wall_))) {return "sensors";}
    if (ekf_ && (!localization_ok_ || !fresh(localization_wall_))) {return "localization";}
    if (map_ && (!map_ok_ || !single_authority("map->odom") || count_publishers("/map") != 1)) {return "map";}
    if (mode_ == "navigation" && (!navigation_ok_ || !fresh(navigation_wall_))) {return "navigation";}
    return "";
  }
  std::string controller_state(const std::string & name) const
  {
    auto found = controllers_.find(name);
    return found == controllers_.end() ? "missing" : found->second;
  }
  void poll_controllers()
  {
    if (list_id_ >= 0) {
      if (wall() - list_sent_ < 2.0) {return;}
      list_client_->remove_pending_request(list_id_); list_id_ = -1;
    }
    if (!list_client_->service_is_ready()) {return;}
    auto pending = list_client_->async_send_request(std::make_shared<ListControllers::Request>(),
      [this](rclcpp::Client<ListControllers>::SharedFuture future) {
        controllers_.clear();
        for (const auto & item : future.get()->controller) {controllers_[item.name] = item.state;}
        controllers_wall_ = wall(); list_id_ = -1;
      });
    list_id_ = pending.request_id; list_sent_ = wall();
  }
  void set_safety(bool enabled)
  {
    if (safety_pending_) {
      if (wall() - safety_sent_ < 2.0) {return;}
      safety_client_->remove_pending_request(safety_id_); safety_pending_ = false;
    }
    if (!safety_client_->service_is_ready()) {return;}
    auto request = std::make_shared<SetBool::Request>(); request->data = enabled;
    safety_pending_ = true; safety_sent_ = wall();
    auto pending = safety_client_->async_send_request(request,
      [this, enabled](rclcpp::Client<SetBool>::SharedFuture future) {
        safety_pending_ = false;
        if (!future.get()->success) {reason_ = future.get()->message; return;}
        safety_enabled_ = enabled;
        if (enabled && !stopping_ && readiness_problem().empty()) {
          armed_ = true; startup_complete_ = true; state_ = "ready";
          reason_ = "all_required_components_ready";
          RCLCPP_INFO(get_logger(), "READY mode=%s backend=%s", mode_.c_str(), backend_.c_str());
        }
        if (!enabled) {disabled_ack_ = true; disabled_wall_ = wall();}
      });
    safety_id_ = pending.request_id;
  }
  void deactivate(const std::string & name)
  {
    if (switch_pending_ || !switch_client_->service_is_ready()) {return;}
    if (controller_state(name) == "inactive") {return;}
    auto request = std::make_shared<SwitchController::Request>();
    request->deactivate_controllers = {name};
    request->strictness = SwitchController::Request::BEST_EFFORT;
    request->timeout.sec = 2;
    switch_pending_ = true;
    switch_client_->async_send_request(request, [this, name](rclcpp::Client<SwitchController>::SharedFuture future) {
        switch_pending_ = false;
        if (!future.get()->ok) {reason_ = "deactivate_failed:" + name;}
        else {RCLCPP_INFO(get_logger(), "DEACTIVATED %s", name.c_str());}
      });
  }
  void stop_tick()
  {
    ready_ = false;
    if (!controlled_) {finish_stop(); return;}
    if (wall() - stop_start_ > shutdown_timeout_) {
      state_ = "shutdown_failed"; reason_ = "shutdown_timeout_output_inhibited";
      if (!disabled_ack_) {set_safety(false);}
      return;  // Leave the graph available for diagnosis; never claim a successful stop.
    }
    if (!disabled_ack_) {set_safety(false); return;}
    if (!stop_confirmed_) {
      reason_ = "waiting_for_zero_wheels_and_odom";
      const bool zero = fresh(joints_wall_) && fresh(odom_wall_) &&
        joints_ok_ && odom_ok_ && wheel_speed_ < 0.10 && odom_speed_ < 0.02;
      if (!zero) {zero_since_ = 0; return;}
      if (zero_since_ == 0) {zero_since_ = wall();}
      if (wall() - zero_since_ < stop_dwell_ || wall() - disabled_wall_ < stop_dwell_) {return;}
      stop_confirmed_ = true;
      RCLCPP_INFO(get_logger(), "STOP_CONFIRMED wheels_and_odom_zero");
    }
    if (controller_state("mecanum_drive_controller") != "inactive") {
      reason_ = "deactivating_drive"; deactivate("mecanum_drive_controller"); return;
    }
    if (controller_state("joint_state_broadcaster") != "inactive") {
      reason_ = "deactivating_broadcaster"; deactivate("joint_state_broadcaster"); return;
    }
    finish_stop();
  }
  void finish_stop()
  {
    if (state_ != "stopped") {
      state_ = "stopped"; reason_ = "controllers_inactive_processes_may_exit";
      stopped_wall_ = wall();
      RCLCPP_INFO(get_logger(), "STOPPED coordinated_shutdown_complete");
    }
    if (wall() - stopped_wall_ > 0.5) {done_ = true;}
  }
  void tick()
  {
    if (stopping_) {stop_tick(); publish(); return;}
    const auto problem = readiness_problem();
    if (armed_ && (!problem.empty() || (controlled_ && !safety_enabled_))) {
      armed_ = false; state_ = "inhibited"; reason_ = problem.empty() ? "safety_disabled" : problem;
      RCLCPP_ERROR(get_logger(), "INHIBITED %s; explicit /system/arm required", reason_.c_str());
    }
    if (!armed_ && controlled_ && safety_enabled_ && !safety_pending_) {set_safety(false);}
    if (!problem.empty()) {reason_ = problem;}
    if (problem.empty() && !auto_arm_ && !startup_complete_) {
      startup_complete_ = true; state_ = "disarmed"; reason_ = "explicit_arm_required";
    }
    if (!startup_complete_ && wall() - start_wall_ > startup_timeout_) {
      state_ = "startup_failed"; reason_ = "startup_timeout:" + problem;
      exit_code_ = 1; done_ = true;
      RCLCPP_ERROR(get_logger(), "%s", reason_.c_str());
    } else if (problem.empty() && !armed_ && !safety_pending_ &&
      (arm_requested_ || (!auto_arm_attempted_ && auto_arm_ && !startup_complete_)))
    {
      if (controlled_) {
        state_ = "arming"; set_safety(true);
        // Discovery of the service may lag behind the safety diagnostics.
        // Only consume the request after it has actually been sent.
        if (safety_pending_) {arm_requested_ = false; auto_arm_attempted_ = true;}
      } else {
        arm_requested_ = false; auto_arm_attempted_ = true;
        armed_ = true; startup_complete_ = true; state_ = "ready"; reason_ = "description_ready";
      }
    }
    ready_ = armed_ && problem.empty();
    publish();
  }
  void publish()
  {
    std_msgs::msg::Bool ready; ready.data = ready_; ready_pub_->publish(ready);
    diagnostic_msgs::msg::DiagnosticArray array; array.header.stamp = now();
    diagnostic_msgs::msg::DiagnosticStatus status;
    status.name = "dgbot_bringup/system"; status.hardware_id = backend_;
    status.level = ready_ || state_ == "stopped" ? 0 :
      (state_ == "startup_failed" || state_ == "shutdown_failed" || state_ == "inhibited" ? 2 : 1);
    status.message = state_ + ":" + reason_;
    for (const auto & pair : std::vector<std::pair<std::string, std::string>>{
        {"mode", mode_}, {"backend", backend_}, {"state", state_}, {"reason", reason_},
        {"drive_state", controller_state("mecanum_drive_controller")},
        {"broadcaster_state", controller_state("joint_state_broadcaster")}})
    {
      diagnostic_msgs::msg::KeyValue value; value.key = pair.first; value.value = pair.second;
      status.values.push_back(value);
    }
    array.status.push_back(status); diagnostics_pub_->publish(array);
  }

  const std::vector<std::string> wheels_ = {"front_left_wheel_joint", "front_right_wheel_joint",
    "rear_left_wheel_joint", "rear_right_wheel_joint"};
  std::string mode_, backend_, state_{"starting"}, reason_{"waiting_for_components"};
  std::string safety_reason_{"waiting_for_status"};
  bool controlled_{false}, sensors_{false}, ekf_{false}, map_{false}, auto_arm_{true};
  bool description_ok_{false}, joints_ok_{false}, odom_ok_{false}, safety_ok_{false};
  bool safety_enabled_{false}, scan_ok_{false}, imu_ok_{false}, localization_ok_{false};
  bool navigation_ok_{false}, map_ok_{false}, armed_{false}, ready_{false};
  bool startup_complete_{false}, auto_arm_attempted_{false}, arm_requested_{false};
  bool stopping_{false}, stop_confirmed_{false}, disabled_ack_{false}, done_{false};
  bool safety_pending_{false}, switch_pending_{false};
  int exit_code_{0};
  std::int64_t list_id_{-1}, safety_id_{-1};
  double startup_timeout_, input_timeout_, shutdown_timeout_, stop_dwell_, start_wall_;
  double joints_wall_{0}, odom_wall_{0}, safety_wall_{0}, controllers_wall_{0};
  double scan_wall_{0}, imu_wall_{0}, localization_wall_{0}, navigation_wall_{0};
  double wheel_speed_{0}, odom_speed_{0}, list_sent_{0}, safety_sent_{0};
  double stop_start_{0}, disabled_wall_{0}, zero_since_{0}, stopped_wall_{0};
  std::map<std::string, std::string> controllers_;
  std::map<std::string, std::map<std::string, double>> authorities_;
  std::vector<rclcpp::SubscriptionBase::SharedPtr> subscriptions_;
  rclcpp::Publisher<std_msgs::msg::Bool>::SharedPtr ready_pub_;
  rclcpp::Publisher<diagnostic_msgs::msg::DiagnosticArray>::SharedPtr diagnostics_pub_;
  rclcpp::Client<SetBool>::SharedPtr safety_client_, nav_client_;
  rclcpp::Client<ListControllers>::SharedPtr list_client_;
  rclcpp::Client<SwitchController>::SharedPtr switch_client_;
  rclcpp::Service<Trigger>::SharedPtr health_service_, arm_service_, shutdown_service_;
  rclcpp::TimerBase::SharedPtr timer_, controller_timer_;
};
}  // namespace dgbot_bringup

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  int result = 1;
  try {
    auto node = std::make_shared<dgbot_bringup::SystemSupervisor>();
    while (rclcpp::ok() && !node->done()) {
      rclcpp::spin_some(node); std::this_thread::sleep_for(std::chrono::milliseconds(5));
    }
    result = node->exit_code();
  } catch (const std::exception & error) {
    RCLCPP_FATAL(rclcpp::get_logger("system_supervisor"), "%s", error.what());
  }
  rclcpp::shutdown();
  return result;
}
