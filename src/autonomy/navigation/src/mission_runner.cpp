// A finite ROS action client: Nav2 owns planning/control; this sequences goals.
#include <chrono>
#include <cmath>
#include <memory>
#include <stdexcept>
#include <string>
#include <thread>
#include <vector>
#include "rclcpp/rclcpp.hpp"
#include "rclcpp_action/rclcpp_action.hpp"
#include "nav2_msgs/action/navigate_to_pose.hpp"
#include "std_msgs/msg/bool.hpp"
#include "std_msgs/msg/string.hpp"
#include "std_srvs/srv/set_bool.hpp"

namespace dgbot_navigation
{
class MissionRunner : public rclcpp::Node
{
  using Action = nav2_msgs::action::NavigateToPose;
  using Handle = rclcpp_action::ClientGoalHandle<Action>;
public:
  MissionRunner() : Node("mission_runner")
  {
    if (!get_parameter("use_sim_time").as_bool()) {
      throw std::runtime_error("mission_runner is simulation-only");
    }
    names_ = declare_parameter<std::vector<std::string>>("waypoint_names", {"A", "B", "A"});
    x_ = declare_parameter<std::vector<double>>("waypoint_x", {0.0, -0.5, 0.0});
    y_ = declare_parameter<std::vector<double>>("waypoint_y", {0.0, 1.5, 0.0});
    yaw_ = declare_parameter<std::vector<double>>("waypoint_yaw", {0.0, 0.0, 0.0});
    startup_ = declare_parameter<double>("startup_timeout", 90.0);
    goal_timeout_ = declare_parameter<double>("goal_timeout", 90.0);
    mission_timeout_ = declare_parameter<double>("mission_timeout", 240.0);
    dwell_ = declare_parameter<double>("dwell_time", 1.0);
    if (names_.empty() || names_.size() != x_.size() || x_.size() != y_.size() ||
      x_.size() != yaw_.size() || startup_ <= 0 || goal_timeout_ <= 0 || mission_timeout_ <= 0 || dwell_ < 0 ||
      !std::isfinite(startup_) || !std::isfinite(goal_timeout_) ||
      !std::isfinite(mission_timeout_) || !std::isfinite(dwell_))
    {throw std::runtime_error("Invalid mission parameters");}
    for (std::size_t i = 0; i < x_.size(); ++i) {
      if (!std::isfinite(x_[i]) || !std::isfinite(y_[i]) || !std::isfinite(yaw_[i])) {
        throw std::runtime_error("Non-finite waypoint");
      }
    }
    status_ = create_publisher<std_msgs::msg::String>(
      "/navigation/mission_status", rclcpp::QoS(1).reliable().transient_local());
    client_ = rclcpp_action::create_client<Action>(this, "/navigate_to_pose");
    enable_ = create_client<std_srvs::srv::SetBool>("/navigation/set_enabled");
    ready_sub_ = create_subscription<std_msgs::msg::Bool>(
      "/navigation/ready", rclcpp::QoS(1).reliable().transient_local(),
      [this](std_msgs::msg::Bool::ConstSharedPtr msg) {ready_ = msg->data; ready_wall_ = steady();});
    born_ = steady();
    publish("WAITING");
    timer_ = create_wall_timer(std::chrono::milliseconds(100), [this]() {tick();});
  }
  bool finished() const {return terminal_ && steady() - terminal_wall_ > 1.0;}
  int result() const {return exit_code_;}

private:
  static double steady()
  {
    return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count();
  }
  void publish(const std::string & value)
  {
    std_msgs::msg::String msg;
    msg.data = value;
    status_->publish(msg);
    RCLCPP_INFO(get_logger(), "%s", value.c_str());
  }
  void finish(bool success, const std::string & reason)
  {
    if (terminal_) {return;}
    terminal_ = true;
    exit_code_ = success ? 0 : 1;
    terminal_wall_ = steady();
    terminal_status_ = (success ? "SUCCEEDED: " : "FAILED: ") + reason;
    if (handle_) {client_->async_cancel_goal(handle_);}
    if (enable_->service_is_ready()) {
      auto req = std::make_shared<std_srvs::srv::SetBool::Request>();
      req->data = false;
      enable_->async_send_request(req);
    }
    publish(terminal_status_);
  }
  void send_goal()
  {
    Action::Goal goal;
    goal.pose.header.frame_id = "map";
    goal.pose.header.stamp = now();
    goal.pose.pose.position.x = x_[index_];
    goal.pose.pose.position.y = y_[index_];
    goal.pose.pose.orientation.z = std::sin(yaw_[index_] / 2);
    goal.pose.pose.orientation.w = std::cos(yaw_[index_] / 2);
    pending_ = true;
    sent_ = steady();
    publish("GOAL " + std::to_string(index_ + 1) + ": " + names_[index_]);
    auto options = rclcpp_action::Client<Action>::SendGoalOptions();
    options.goal_response_callback = [this](Handle::SharedPtr handle) {
        pending_ = false;
        handle_ = handle;
        if (!handle) {finish(false, "Goal rejected");}
        // A timeout can occur while goal acceptance is in flight.
        else if (terminal_) {client_->async_cancel_goal(handle);}
      };
    options.result_callback = [this](const Handle::WrappedResult & result) {
        handle_.reset();
        if (terminal_) {return;}
        if (result.code != rclcpp_action::ResultCode::SUCCEEDED) {
          finish(false, "Goal aborted or canceled");
          return;
        }
        publish("REACHED " + names_[index_]);
        ++index_;
        dwell_until_ = steady() + dwell_;
      };
    client_->async_send_goal(goal, options);
  }
  void tick()
  {
    const double wall = steady();
    if (terminal_) {
      // DDS graph discovery may precede the writer/reader association. Keep
      // the terminal state observable during the existing one-second linger
      // instead of relying on a single publication at that boundary.
      publish(terminal_status_);
      return;
    }
    const bool healthy = ready_ && wall - ready_wall_ < 1.0;
    if (!started_) {
      if (wall - born_ > startup_) {finish(false, "Startup timeout"); return;}
      if (!healthy || !client_->action_server_is_ready() || !enable_->service_is_ready()) {return;}
      started_ = true;
      mission_start_ = wall;
    }
    if (!healthy) {finish(false, "Navigation readiness lost"); return;}
    if (wall - mission_start_ > mission_timeout_) {finish(false, "Mission timeout"); return;}
    if (pending_ || handle_) {
      if (wall - sent_ > goal_timeout_) {finish(false, "Goal timeout");}
      return;
    }
    if (wall < dwell_until_) {return;}
    if (index_ == names_.size()) {finish(true, "A -> B -> A complete"); return;}
    send_goal();
  }
  std::vector<std::string> names_;
  std::vector<double> x_, y_, yaw_;
  double startup_, goal_timeout_, mission_timeout_, dwell_;
  double born_{0}, sent_{0}, mission_start_{0}, ready_wall_{0}, dwell_until_{0}, terminal_wall_{0};
  bool ready_{false}, started_{false}, pending_{false}, terminal_{false};
  int exit_code_{1};
  std::size_t index_{0};
  std::string terminal_status_;
  Handle::SharedPtr handle_;
  rclcpp_action::Client<Action>::SharedPtr client_;
  rclcpp::Client<std_srvs::srv::SetBool>::SharedPtr enable_;
  rclcpp::Subscription<std_msgs::msg::Bool>::SharedPtr ready_sub_;
  rclcpp::Publisher<std_msgs::msg::String>::SharedPtr status_;
  rclcpp::TimerBase::SharedPtr timer_;
};
}  // namespace dgbot_navigation

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  int code = 1;
  try {
    auto node = std::make_shared<dgbot_navigation::MissionRunner>();
    while (rclcpp::ok() && !node->finished()) {
      rclcpp::spin_some(node);
      std::this_thread::sleep_for(std::chrono::milliseconds(20));
    }
    if (node->finished()) {code = node->result();}
  } catch (const std::exception & error) {
    RCLCPP_FATAL(rclcpp::get_logger("mission_runner"), "%s", error.what());
  }
  rclcpp::shutdown();
  return code;
}
