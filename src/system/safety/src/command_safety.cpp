#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <functional>
#include <memory>
#include <sstream>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

#include "diagnostic_msgs/msg/diagnostic_array.hpp"
#include "diagnostic_msgs/msg/diagnostic_status.hpp"
#include "diagnostic_msgs/msg/key_value.hpp"
#include "geometry_msgs/msg/twist_stamped.hpp"
#include "rclcpp/rclcpp.hpp"
#include "std_msgs/msg/bool.hpp"
#include "std_srvs/srv/set_bool.hpp"
#include "std_srvs/srv/trigger.hpp"

namespace dgbot_safety
{

using TwistStamped = geometry_msgs::msg::TwistStamped;

struct CommandSource
{
  CommandSource(
    std::string source_name, std::string source_topic, std::int64_t source_priority,
    double source_timeout, bool source_allowed)
  : name(std::move(source_name)), topic(std::move(source_topic)),
    priority(source_priority), timeout(source_timeout), allowed(source_allowed)
  {}

  std::string name;
  std::string topic;
  std::int64_t priority{0};
  double timeout{0.0};
  bool allowed{true};
  bool syntactically_valid{false};
  double arrival_wall{0.0};
  std::uint64_t accepted{0};
  std::uint64_t rejected{0};
  TwistStamped command;
};

class CommandSafety : public rclcpp::Node
{
public:
  CommandSafety()
  : Node("command_safety")
  {
    enabled_ = declare_parameter<bool>("enabled_on_start", true);
    allow_test_ = declare_parameter<bool>("allow_test_source", false);
    require_estop_heartbeat_ = declare_parameter<bool>("require_estop_heartbeat", false);
    output_rate_hz_ = declare_parameter<double>("output_rate_hz", 50.0);
    wall_timeout_ = declare_parameter<double>("wall_timeout", 0.35);
    estop_heartbeat_timeout_ = declare_parameter<double>("estop_heartbeat_timeout", 0.50);
    future_tolerance_ = declare_parameter<double>("future_tolerance", 0.05);
    max_linear_speed_ = declare_parameter<double>("max_linear_speed", 0.20);
    max_angular_speed_ = declare_parameter<double>("max_angular_speed", 0.50);
    frame_id_ = declare_parameter<std::string>("command_frame_id", "base_footprint");
    use_sim_time_ = get_parameter("use_sim_time").as_bool();

    sources_ = {
      {"navigation", "/cmd_vel/nav", declare_parameter<int>("nav_priority", 100),
        declare_parameter<double>("nav_timeout", 0.30), true},
      {"teleop", "/cmd_vel/teleop", declare_parameter<int>("teleop_priority", 200),
        declare_parameter<double>("teleop_timeout", 0.25), true},
      {"test", "/cmd_vel/test", declare_parameter<int>("test_priority", 300),
        declare_parameter<double>("test_timeout", 0.25), allow_test_},
    };
    validate_parameters();

    const auto command_qos = rclcpp::QoS(rclcpp::KeepLast(10)).reliable();
    for (std::size_t index = 0; index < sources_.size(); ++index) {
      subscriptions_.push_back(create_subscription<TwistStamped>(
        sources_[index].topic, command_qos,
        [this, index](TwistStamped::ConstSharedPtr message) {receive(index, *message);}));
    }

    estop_subscription_ = create_subscription<std_msgs::msg::Bool>(
      "/safety/estop", rclcpp::QoS(1).reliable().transient_local(),
      [this](std_msgs::msg::Bool::ConstSharedPtr message) {
        estop_input_ = message->data;
        estop_arrival_wall_ = steady_now();
        if (estop_input_) {
          estop_latched_ = true;
          clear_commands();
          RCLCPP_ERROR(get_logger(), "Logical E-stop latched");
        }
      });

    output_ = create_publisher<TwistStamped>(
      "/cmd_vel/safe", rclcpp::QoS(rclcpp::KeepLast(10)).reliable());
    diagnostics_ = create_publisher<diagnostic_msgs::msg::DiagnosticArray>(
      "/safety/status", rclcpp::QoS(rclcpp::KeepLast(10)).reliable());

    reset_service_ = create_service<std_srvs::srv::Trigger>(
      "/safety/reset",
      [this](const std::shared_ptr<std_srvs::srv::Trigger::Request>,
        std::shared_ptr<std_srvs::srv::Trigger::Response> response) {reset(response);});
    enable_service_ = create_service<std_srvs::srv::SetBool>(
      "/safety/set_enabled",
      [this](const std::shared_ptr<std_srvs::srv::SetBool::Request> request,
        std::shared_ptr<std_srvs::srv::SetBool::Response> response) {
        set_enabled(request->data, response);
      });

    const auto period = std::chrono::duration<double>(1.0 / output_rate_hz_);
    timer_ = create_wall_timer(
      std::chrono::duration_cast<std::chrono::nanoseconds>(period), [this]() {tick();});
    graph_timer_ = create_wall_timer(std::chrono::milliseconds(200), [this]() {audit_authority();});
    diagnostics_timer_ = create_wall_timer(
      std::chrono::milliseconds(100), [this]() {publish_diagnostics();});

    RCLCPP_INFO(
      get_logger(),
      "Command safety active: test_source=%s estop_heartbeat=%s output=%.1f Hz",
      allow_test_ ? "allowed" : "blocked",
      require_estop_heartbeat_ ? "required" : "not-required", output_rate_hz_);
  }

private:
  static double steady_now()
  {
    return std::chrono::duration<double>(
      std::chrono::steady_clock::now().time_since_epoch()).count();
  }

  void validate_parameters() const
  {
    const auto positive_finite = [](double value) {return value > 0.0 && std::isfinite(value);};
    if (!positive_finite(output_rate_hz_) || !positive_finite(wall_timeout_) ||
      !positive_finite(estop_heartbeat_timeout_) || future_tolerance_ < 0.0 ||
      !std::isfinite(future_tolerance_) || !positive_finite(max_linear_speed_) ||
      !positive_finite(max_angular_speed_) || frame_id_.empty())
    {
      throw std::runtime_error("Invalid dgbot_safety parameter");
    }
    for (const auto & source : sources_) {
      if (!positive_finite(source.timeout) || source.priority < 0) {
        throw std::runtime_error("Invalid command-source timeout or priority");
      }
    }
  }

  bool valid_shape(const TwistStamped & message) const
  {
    const auto & twist = message.twist;
    return message.header.frame_id == frame_id_ &&
      message.header.stamp.sec >= 0 &&
      std::isfinite(twist.linear.x) && std::isfinite(twist.linear.y) &&
      std::isfinite(twist.linear.z) && std::isfinite(twist.angular.x) &&
      std::isfinite(twist.angular.y) && std::isfinite(twist.angular.z) &&
      twist.linear.z == 0.0 && twist.angular.x == 0.0 && twist.angular.y == 0.0 &&
      std::hypot(twist.linear.x, twist.linear.y) <= max_linear_speed_ &&
      std::abs(twist.angular.z) <= max_angular_speed_;
  }

  void receive(std::size_t index, const TwistStamped & message)
  {
    auto & source = sources_.at(index);
    source.command = message;
    source.arrival_wall = steady_now();
    source.syntactically_valid = source.allowed && valid_shape(message);
    if (source.syntactically_valid) {
      ++source.accepted;
    } else {
      ++source.rejected;
    }
  }

  bool recent(const CommandSource & source) const
  {
    if (!source.allowed || !source.syntactically_valid || source.arrival_wall <= 0.0 ||
      steady_now() - source.arrival_wall > wall_timeout_)
    {
      return false;
    }
    const auto stamp = rclcpp::Time(source.command.header.stamp, get_clock()->get_clock_type());
    if (stamp.nanoseconds() <= 0) {
      return false;
    }
    const double age = (now() - stamp).seconds();
    return std::isfinite(age) && age >= -future_tolerance_ && age <= source.timeout;
  }

  bool estop_heartbeat_ok() const
  {
    return !require_estop_heartbeat_ ||
      (estop_arrival_wall_ > 0.0 && steady_now() - estop_arrival_wall_ <= estop_heartbeat_timeout_);
  }

  void clear_commands()
  {
    for (auto & source : sources_) {
      source.syntactically_valid = false;
      source.arrival_wall = 0.0;
    }
  }

  void audit_authority()
  {
    // One endpoint is ours. Counting endpoints, rather than node names, also
    // detects a second process started accidentally with the same ROS name.
    const auto endpoints = get_publishers_info_by_topic("/cmd_vel/safe");
    const auto own = std::count_if(
      endpoints.begin(), endpoints.end(), [this](const auto & endpoint) {
        return endpoint.node_name() == get_name() &&
               endpoint.node_namespace() == get_namespace();
      });
    const std::size_t external = endpoints.size() - std::min<std::size_t>(own, 1);
    external_safe_publishers_ = external;
    if (external > 0) {
      authority_fault_latched_ = true;
      clear_commands();
    }
    if (!estop_heartbeat_ok()) {
      estop_latched_ = true;
      clear_commands();
    }
  }

  CommandSource * selected_source()
  {
    CommandSource * selected = nullptr;
    for (auto & source : sources_) {
      if (recent(source) && (!selected || source.priority > selected->priority)) {
        selected = &source;
      }
    }
    return selected;
  }

  std::pair<bool, std::string> inhibit_reason() const
  {
    if (authority_fault_latched_) {return {true, "unauthorized_safe_publisher"};}
    if (estop_input_) {return {true, "estop_input_active"};}
    if (estop_latched_) {return {true, "estop_latched"};}
    if (clock_stalled_) {return {true, "clock_stalled"};}
    if (!enabled_) {return {true, "disabled"};}
    return {false, "none"};
  }

  void update_clock_watchdog(const rclcpp::Time & stamp)
  {
    if (!use_sim_time_) {
      clock_stalled_ = false;
      return;
    }
    const auto nanoseconds = stamp.nanoseconds();
    if (nanoseconds <= 0) {
      clock_stalled_ = true;
      return;
    }
    const double wall = steady_now();
    if (last_ros_time_ns_ == 0 || nanoseconds > last_ros_time_ns_) {
      last_ros_time_ns_ = nanoseconds;
      last_clock_progress_wall_ = wall;
      clock_stalled_ = false;
      return;
    }
    if (nanoseconds < last_ros_time_ns_) {
      clear_commands();
      last_ros_time_ns_ = nanoseconds;
      last_clock_progress_wall_ = wall;
      clock_stalled_ = false;
      return;
    }
    clock_stalled_ = last_clock_progress_wall_ <= 0.0 ||
      wall - last_clock_progress_wall_ > wall_timeout_;
  }

  void tick()
  {
    TwistStamped output;
    output.header.frame_id = frame_id_;
    const auto stamp = now();
    output.header.stamp = stamp;
    update_clock_watchdog(stamp);
    selected_name_ = "none";
    auto inhibit = inhibit_reason();
    reason_ = inhibit.second;
    if (!inhibit.first) {
      if (auto * source = selected_source()) {
        output = source->command;
        selected_name_ = source->name;
        reason_ = "command_forwarded";
      } else {
        reason_ = "no_fresh_source";
      }
    }
    // Before the first simulated /clock sample, a zero timestamp makes the
    // downstream controller treat the message as unstamped. Its own startup
    // state is already zero, so wait instead of emitting an invalid command.
    if (stamp.nanoseconds() > 0) {
      output_->publish(output);
    } else {
      selected_name_ = "none";
      reason_ = "waiting_for_clock";
    }
  }

  static diagnostic_msgs::msg::KeyValue key_value(
    const std::string & key, const std::string & value)
  {
    diagnostic_msgs::msg::KeyValue result;
    result.key = key;
    result.value = value;
    return result;
  }

  void publish_diagnostics()
  {
    diagnostic_msgs::msg::DiagnosticArray array;
    array.header.stamp = now();
    diagnostic_msgs::msg::DiagnosticStatus status;
    status.name = "dgbot_safety/command_authority";
    status.hardware_id = "software";
    if (authority_fault_latched_ || estop_latched_ || estop_input_ || clock_stalled_) {
      status.level = diagnostic_msgs::msg::DiagnosticStatus::ERROR;
    } else if (!enabled_ || selected_name_ == "none") {
      status.level = diagnostic_msgs::msg::DiagnosticStatus::WARN;
    } else {
      status.level = diagnostic_msgs::msg::DiagnosticStatus::OK;
    }
    status.message = reason_;
    status.values = {
      key_value("enabled", enabled_ ? "true" : "false"),
      key_value("selected_source", selected_name_),
      key_value("estop_input", estop_input_ ? "true" : "false"),
      key_value("estop_latched", estop_latched_ ? "true" : "false"),
      key_value("authority_fault_latched", authority_fault_latched_ ? "true" : "false"),
      key_value("external_safe_publishers", std::to_string(external_safe_publishers_)),
      key_value("clock_stalled", clock_stalled_ ? "true" : "false"),
      key_value("test_source_allowed", allow_test_ ? "true" : "false"),
    };
    for (const auto & source : sources_) {
      status.values.push_back(key_value(
        source.name + "_accepted", std::to_string(source.accepted)));
      status.values.push_back(key_value(
        source.name + "_rejected", std::to_string(source.rejected)));
    }
    array.status.push_back(status);
    diagnostics_->publish(array);
  }

  void reset(std::shared_ptr<std_srvs::srv::Trigger::Response> response)
  {
    audit_authority();
    if (estop_input_) {
      response->success = false;
      response->message = "E-stop input is still active";
      return;
    }
    if (!estop_heartbeat_ok()) {
      response->success = false;
      response->message = "E-stop heartbeat is absent or stale";
      return;
    }
    if (external_safe_publishers_ > 0) {
      response->success = false;
      response->message = "Unauthorized /cmd_vel/safe publisher is still present";
      return;
    }
    estop_latched_ = false;
    authority_fault_latched_ = false;
    clear_commands();
    response->success = true;
    response->message = "Logical safety latch reset; fresh command required";
  }

  void set_enabled(
    bool requested, std::shared_ptr<std_srvs::srv::SetBool::Response> response)
  {
    if (!requested) {
      enabled_ = false;
      clear_commands();
      response->success = true;
      response->message = "Command output disabled";
      return;
    }
    const auto inhibit = inhibit_reason();
    if (inhibit.first && inhibit.second != "disabled") {
      response->success = false;
      response->message = "Cannot enable while inhibited: " + inhibit.second;
      return;
    }
    enabled_ = true;
    clear_commands();
    response->success = true;
    response->message = "Command output enabled; fresh command required";
  }

  bool enabled_{true};
  bool allow_test_{false};
  bool require_estop_heartbeat_{false};
  bool use_sim_time_{false};
  bool estop_input_{false};
  bool estop_latched_{false};
  bool authority_fault_latched_{false};
  bool clock_stalled_{false};
  double output_rate_hz_{50.0};
  double wall_timeout_{0.35};
  double estop_heartbeat_timeout_{0.50};
  double future_tolerance_{0.05};
  double max_linear_speed_{0.20};
  double max_angular_speed_{0.50};
  double estop_arrival_wall_{0.0};
  double last_clock_progress_wall_{0.0};
  std::int64_t last_ros_time_ns_{0};
  std::size_t external_safe_publishers_{0};
  std::string frame_id_;
  std::string selected_name_{"none"};
  std::string reason_{"starting"};
  std::vector<CommandSource> sources_;
  std::vector<rclcpp::Subscription<TwistStamped>::SharedPtr> subscriptions_;
  rclcpp::Subscription<std_msgs::msg::Bool>::SharedPtr estop_subscription_;
  rclcpp::Publisher<TwistStamped>::SharedPtr output_;
  rclcpp::Publisher<diagnostic_msgs::msg::DiagnosticArray>::SharedPtr diagnostics_;
  rclcpp::Service<std_srvs::srv::Trigger>::SharedPtr reset_service_;
  rclcpp::Service<std_srvs::srv::SetBool>::SharedPtr enable_service_;
  rclcpp::TimerBase::SharedPtr timer_;
  rclcpp::TimerBase::SharedPtr graph_timer_;
  rclcpp::TimerBase::SharedPtr diagnostics_timer_;
};

}  // namespace dgbot_safety

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  try {
    rclcpp::spin(std::make_shared<dgbot_safety::CommandSafety>());
  } catch (const std::exception & error) {
    RCLCPP_FATAL(rclcpp::get_logger("command_safety"), "%s", error.what());
    rclcpp::shutdown();
    return 1;
  }
  rclcpp::shutdown();
  return 0;
}
