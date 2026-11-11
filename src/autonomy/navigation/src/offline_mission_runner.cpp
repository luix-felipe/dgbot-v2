#include "dgbot_navigation/offline_ros.hpp"

#include <cmath>
#include <memory>
#include <string>
#include <vector>

#include "nav2_msgs/action/navigate_to_pose.hpp"
#include "rclcpp_action/rclcpp_action.hpp"
#include "std_msgs/msg/bool.hpp"
#include "std_srvs/srv/set_bool.hpp"
#include "std_srvs/srv/trigger.hpp"

namespace dgbot_navigation
{
// Explicit-start action client for fixture_map only. No wheel/velocity publisher.
// The independent guard expires its lease if this process disappears while the
// action server is still executing. Cancel acceptance is not physical stop.
class OfflineMissionRunner : public rclcpp::Node
{
  using Action = nav2_msgs::action::NavigateToPose;
  using Handle = rclcpp_action::ClientGoalHandle<Action>;
public:
  OfflineMissionRunner() : Node("offline_mission_runner")
  {
    offline::require_fixture(*this);
    goal_timeout_ = offline::parameter<double>(*this, "goal_timeout", 5.0);
    mission_timeout_ = offline::parameter<double>(*this, "mission_timeout", 20.0);
    ready_timeout_ = offline::parameter<double>(*this, "ready_timeout", 0.5);
    if (!std::isfinite(goal_timeout_) || !std::isfinite(mission_timeout_) ||
      !std::isfinite(ready_timeout_) || goal_timeout_ <= 0 || goal_timeout_ > 60 ||
      mission_timeout_ < goal_timeout_ || mission_timeout_ > 300 || ready_timeout_ <= 0 || ready_timeout_ > 2)
    {throw std::invalid_argument("Invalid finite fixture mission deadlines");}
    clock_guard_ = add_on_set_parameters_callback([](const std::vector<rclcpp::Parameter> & parameters) {
        rcl_interfaces::msg::SetParametersResult result; result.successful = true;
        for (const auto & p : parameters) {
          if (p.get_name() == "use_sim_time" && p.as_bool()) {
            result.successful = false; result.reason = "Fixture clock is immutable";
          }
        }
        return result;
      });
    client_ = rclcpp_action::create_client<Action>(this, "navigate_to_pose");
    disable_ = create_client<std_srvs::srv::SetBool>("set_enabled");
    lease_ = create_publisher<diagnostic_msgs::msg::DiagnosticArray>("mission/lease", 10);
    ready_sub_ = create_subscription<std_msgs::msg::Bool>("ready", rclcpp::QoS(1).reliable().transient_local(),
      [this](std_msgs::msg::Bool::ConstSharedPtr msg) {ready_ = msg->data; ready_wall_ = offline::steady();});
    start_ = create_service<std_srvs::srv::Trigger>("mission/start", [this](
        std_srvs::srv::Trigger::Request::SharedPtr, std_srvs::srv::Trigger::Response::SharedPtr response) {
        response->success = phase_ == "IDLE" && fresh_ready() && client_->action_server_is_ready();
        response->message = "Explicit synthetic mission only; no physical release";
        if (response->success) {born_ = offline::steady(); send_goal();}
      });
    cancel_ = create_service<std_srvs::srv::Trigger>("mission/cancel", [this](
        std_srvs::srv::Trigger::Request::SharedPtr, std_srvs::srv::Trigger::Response::SharedPtr response) {
        response->success = phase_ == "WAITING" || phase_ == "ACTIVE";
        response->message = "Cancellation requested; no stop confirmation";
        if (response->success) {finish("CANCELLED");}
      });
    timer_ = create_wall_timer(std::chrono::milliseconds(50), [this]() {
        const auto wall = offline::steady();
        if (phase_ == "WAITING" || phase_ == "ACTIVE") {
          if (!fresh_ready()) {finish("FAULT");}
          else if (wall-born_ > mission_timeout_ || wall-sent_ > goal_timeout_) {finish("FAULT");}
        }
        publish_lease();
      });
  }
private:
  bool fresh_ready() const {return ready_ && offline::steady()-ready_wall_ < ready_timeout_;}
  bool terminal() const {return phase_ == "FAULT" || phase_ == "COMPLETE" || phase_ == "CANCELLED";}
  static std::string uuid(const rclcpp_action::GoalUUID & id)
  {
    constexpr char digits[] = "0123456789abcdef"; std::string text;
    for (const auto value : id) {text += digits[value >> 4]; text += digits[value & 15];}
    return text;
  }
  void publish_lease()
  {
    diagnostic_msgs::msg::DiagnosticArray report; report.header.stamp = now();
    diagnostic_msgs::msg::DiagnosticStatus status;
    status.name = "dgbot_navigation/mission_lease"; status.hardware_id = offline::identity;
    status.level = phase_ == "FAULT" ? 2 : 0; status.message = phase_;
    offline::field(status, "sequence", std::to_string(++sequence_));
    offline::field(status, "goal_id", phase_ == "ACTIVE" ? goal_id_ : "");
    offline::field(status, "session_id", offline::session_id); offline::field(status, "map_id", offline::map_id);
    report.status.push_back(std::move(status)); lease_->publish(report);
  }
  void finish(const std::string & phase)
  {
    if (terminal()) {return;}
    phase_ = phase; goal_id_.clear();
    if (handle_) {client_->async_cancel_goal(handle_);}
    if (disable_->service_is_ready()) {
      auto request = std::make_shared<std_srvs::srv::SetBool::Request>(); request->data = false;
      disable_->async_send_request(request);
    }
    publish_lease();
  }
  void send_goal()
  {
    phase_ = "WAITING"; goal_id_.clear(); sent_ = offline::steady(); publish_lease();
    Action::Goal goal; goal.pose.header.frame_id = "fixture_map"; goal.pose.header.stamp = now();
    // Deliberately synthetic A -> B -> A; never coordinates of sim-v001 or the AMR.
    goal.pose.pose.position.x = index_ == 1 ? 0.5 : 0;
    goal.pose.pose.position.y = index_ == 1 ? 0.3 : 0;
    goal.pose.pose.orientation.w = 1;
    auto options = rclcpp_action::Client<Action>::SendGoalOptions();
    options.goal_response_callback = [this](Handle::SharedPtr handle) {
        if (!handle) {finish("FAULT"); return;}
        // Timeout/cancellation may happen before acceptance. A late server
        // response must be canceled, never resurrect the terminal mission.
        if (terminal()) {client_->async_cancel_goal(handle); return;}
        handle_ = handle; goal_id_ = uuid(handle->get_goal_id()); phase_ = "ACTIVE"; publish_lease();
      };
    options.result_callback = [this](const Handle::WrappedResult & result) {
        if (terminal()) {return;}
        if (!handle_ || result.goal_id != handle_->get_goal_id()) {finish("FAULT"); return;}
        handle_.reset();
        if (result.code != rclcpp_action::ResultCode::SUCCEEDED || !result.result || result.result->error_code != 0) {
          finish("FAULT"); return;
        }
        if (++index_ == 3) {finish("COMPLETE");}
        else {send_goal();}
      };
    client_->async_send_goal(goal, options);
  }
  std::string phase_{"IDLE"}, goal_id_;
  std::uint64_t sequence_{};
  std::size_t index_{};
  double goal_timeout_{}, mission_timeout_{}, ready_timeout_{}, ready_wall_{}, born_{}, sent_{};
  bool ready_{};
  Handle::SharedPtr handle_;
  rclcpp_action::Client<Action>::SharedPtr client_;
  rclcpp::Client<std_srvs::srv::SetBool>::SharedPtr disable_;
  rclcpp::Publisher<diagnostic_msgs::msg::DiagnosticArray>::SharedPtr lease_;
  rclcpp::Subscription<std_msgs::msg::Bool>::SharedPtr ready_sub_;
  rclcpp::Service<std_srvs::srv::Trigger>::SharedPtr start_, cancel_;
  rclcpp::node_interfaces::OnSetParametersCallbackHandle::SharedPtr clock_guard_;
  rclcpp::TimerBase::SharedPtr timer_;
};
}  // namespace dgbot_navigation

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv); int result = 0;
  try {rclcpp::spin(std::make_shared<dgbot_navigation::OfflineMissionRunner>());}
  catch (const std::exception & error) {
    RCLCPP_ERROR(rclcpp::get_logger("offline_mission_runner"), "%s", error.what()); result = 2;
  }
  rclcpp::shutdown(); return result;
}
