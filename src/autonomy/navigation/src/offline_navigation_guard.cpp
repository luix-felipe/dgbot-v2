#include "dgbot_navigation/offline_guard.hpp"
#include "dgbot_navigation/offline_ros.hpp"

#include <limits>
#include <memory>
#include <set>

#include "geometry_msgs/msg/twist_stamped.hpp"
#include "std_msgs/msg/bool.hpp"
#include "std_srvs/srv/set_bool.hpp"
#include "std_srvs/srv/trigger.hpp"

namespace dgbot_navigation
{
// A quarantined fixture instrument. This is NOT a real Nav2 gate or safety node.
class OfflineNavigationGuard : public rclcpp::Node
{
public:
  OfflineNavigationGuard() : Node("offline_navigation_guard")
  {
    offline::require_fixture(*this);
    policy_ = {number("max_acquisition_age"), number("max_arrival_gap"), number("future_tolerance"),
      number("lease_timeout"), number("command_timeout"), number("max_linear_speed"), number("max_angular_speed")};
    guard_ = std::make_unique<offline::Guard>(policy_);
    clock_guard_ = add_on_set_parameters_callback([](const std::vector<rclcpp::Parameter> & parameters) {
        rcl_interfaces::msg::SetParametersResult result; result.successful = true;
        for (const auto & p : parameters) {
          if (p.get_name() == "use_sim_time" && p.as_bool()) {
            result.successful = false; result.reason = "Fixture clock is immutable";
          }
        }
        return result;
      });
    evidence_ = create_subscription<diagnostic_msgs::msg::DiagnosticArray>("evidence", 10,
      [this](diagnostic_msgs::msg::DiagnosticArray::ConstSharedPtr msg, const rclcpp::MessageInfo & info) {
        try {
          const auto envelope = offline::stamp_ns(msg->header.stamp);
          const double envelope_age = (now().nanoseconds()-envelope)*1e-9;
          if (msg->status.size() != offline::inputs.size() || !msg->header.frame_id.empty() ||
            envelope <= 0 || envelope_age < -policy_.future || envelope_age > policy_.max_age)
          {throw std::invalid_argument("Invalid evidence envelope");}
          std::set<std::string> seen;
          for (const auto & component : msg->status) {
            const auto fields = offline::fields(component);
            if (!seen.insert(component.name).second || fields.size() != 1 || !fields.count("acquisition_ns")) {
              throw std::invalid_argument("Incomplete/duplicate evidence");
            }
            const auto acquired = offline::decimal(fields.at("acquisition_ns"));
            if (acquired > static_cast<std::uint64_t>(std::numeric_limits<std::int64_t>::max())) {
              throw std::invalid_argument("Stamp overflow");
            }
            guard_->evidence(component.name, static_cast<std::int64_t>(acquired),
              component.level == diagnostic_msgs::msg::DiagnosticStatus::OK,
              offline::owner(info), now().nanoseconds(), offline::steady());
          }
        } catch (const std::exception &) {guard_->fail("malformed_or_wrong_provenance_evidence");}
      });
    lease_ = create_subscription<diagnostic_msgs::msg::DiagnosticArray>("mission/lease", 10,
      [this](diagnostic_msgs::msg::DiagnosticArray::ConstSharedPtr msg, const rclcpp::MessageInfo & info) {
        try {
          if (msg->status.size() != 1 || !msg->header.frame_id.empty()) {throw std::invalid_argument("Invalid lease");}
          const auto & component = msg->status.front(); const auto fields = offline::fields(component);
          if (component.name != "dgbot_navigation/mission_lease" || fields.size() != 4 ||
            fields.at("session_id") != offline::session_id || fields.at("map_id") != offline::map_id ||
            (component.level != diagnostic_msgs::msg::DiagnosticStatus::OK && component.message != "FAULT"))
          {throw std::invalid_argument("Wrong lease provenance");}
          guard_->lease(offline::decimal(fields.at("sequence")), component.message, fields.at("goal_id"),
            offline::stamp_ns(msg->header.stamp), offline::owner(info), now().nanoseconds(), offline::steady());
        } catch (const std::exception &) {guard_->fail("malformed_or_wrong_provenance_lease");}
      });
    intent_ = create_subscription<geometry_msgs::msg::TwistStamped>("intent", 10,
      [this](geometry_msgs::msg::TwistStamped::ConstSharedPtr msg, const rclcpp::MessageInfo & info) {
        const auto & t = msg->twist;
        guard_->intent({t.linear.x, t.linear.y, t.angular.z}, offline::stamp_ns(msg->header.stamp),
          msg->header.frame_id == "fixture_base" && t.linear.z == 0 && t.angular.x == 0 && t.angular.y == 0,
          offline::owner(info), now().nanoseconds(), offline::steady());
      });
    output_ = create_publisher<geometry_msgs::msg::TwistStamped>("approved_intent", 10);
    ready_ = create_publisher<std_msgs::msg::Bool>("ready", rclcpp::QoS(1).reliable().transient_local());
    status_ = create_publisher<diagnostic_msgs::msg::DiagnosticArray>("status", 10);
    enable_ = create_service<std_srvs::srv::SetBool>("set_enabled", [this](
        std_srvs::srv::SetBool::Request::SharedPtr request, std_srvs::srv::SetBool::Response::SharedPtr response) {
        guard_->tick(now().nanoseconds(), offline::steady());
        response->success = guard_->enable(request->data, now().nanoseconds(), offline::steady());
        response->message = "Synthetic gate only; physical_release=false; new intent required";
      });
    reset_ = create_service<std_srvs::srv::Trigger>("reset", [this](
        std_srvs::srv::Trigger::Request::SharedPtr, std_srvs::srv::Trigger::Response::SharedPtr response) {
        response->success = guard_->reset(now().nanoseconds(), offline::steady());
        response->message = "Reset requires disarmed healthy inputs and IDLE lease; publisher change requires restart";
      });
    health_ = create_service<std_srvs::srv::Trigger>("health", [this](
        std_srvs::srv::Trigger::Request::SharedPtr, std_srvs::srv::Trigger::Response::SharedPtr response) {
        const auto decision = guard_->tick(now().nanoseconds(), offline::steady());
        response->success = decision.ready; response->message = decision.reason+"; physical_release=false";
      });
    timer_ = create_wall_timer(std::chrono::milliseconds(20), [this]() {
        const auto decision = guard_->tick(now().nanoseconds(), offline::steady());
        geometry_msgs::msg::TwistStamped message;
        message.header.frame_id = "fixture_base";
        message.header.stamp = decision.stamp ? rclcpp::Time(decision.stamp) : now();
        message.twist.linear.x = decision.output.x; message.twist.linear.y = decision.output.y;
        message.twist.angular.z = decision.output.yaw; output_->publish(message);
        std_msgs::msg::Bool ready; ready.data = decision.ready; ready_->publish(ready);
        diagnostic_msgs::msg::DiagnosticArray report; report.header.stamp = now();
        diagnostic_msgs::msg::DiagnosticStatus status;
        status.name = "dgbot_navigation/offline_guard"; status.hardware_id = offline::identity;
        status.level = !decision.fault.empty() ? 2 : (decision.ready ? 0 : 1); status.message = decision.reason;
        offline::field(status, "physical_release", "false");
        offline::field(status, "enabled", decision.enabled ? "true" : "false");
        offline::field(status, "fault", decision.fault); offline::field(status, "lease_phase", guard_->phase());
        report.status.push_back(std::move(status)); status_->publish(report);
      });
  }
private:
  double number(const std::string & name) {return offline::parameter<double>(*this, name, 0.0);}
  offline::Policy policy_;
  std::unique_ptr<offline::Guard> guard_;
  rclcpp::node_interfaces::OnSetParametersCallbackHandle::SharedPtr clock_guard_;
  rclcpp::Subscription<diagnostic_msgs::msg::DiagnosticArray>::SharedPtr evidence_, lease_;
  rclcpp::Subscription<geometry_msgs::msg::TwistStamped>::SharedPtr intent_;
  rclcpp::Publisher<geometry_msgs::msg::TwistStamped>::SharedPtr output_;
  rclcpp::Publisher<std_msgs::msg::Bool>::SharedPtr ready_;
  rclcpp::Publisher<diagnostic_msgs::msg::DiagnosticArray>::SharedPtr status_;
  rclcpp::Service<std_srvs::srv::SetBool>::SharedPtr enable_;
  rclcpp::Service<std_srvs::srv::Trigger>::SharedPtr reset_, health_;
  rclcpp::TimerBase::SharedPtr timer_;
};
}  // namespace dgbot_navigation

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv); int result = 0;
  try {rclcpp::spin(std::make_shared<dgbot_navigation::OfflineNavigationGuard>());}
  catch (const std::exception & error) {
    RCLCPP_ERROR(rclcpp::get_logger("offline_navigation_guard"), "%s", error.what()); result = 2;
  }
  rclcpp::shutdown(); return result;
}
