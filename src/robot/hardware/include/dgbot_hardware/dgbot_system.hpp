#pragma once

#include "dgbot_hardware/traction.hpp"

#include <atomic>
#include <diagnostic_msgs/msg/diagnostic_array.hpp>
#include <hardware_interface/system_interface.hpp>
#include <rclcpp/rclcpp.hpp>
#include <std_srvs/srv/set_bool.hpp>

namespace dgbot_hardware
{
// Sprint 13B prototype: physical endpoints are deliberately not implemented.
// Receives four joint velocities via ros2_control, never cmd_vel. It does not
// publish odom/joint_states/TF; those remain controller/broadcaster authorities.
// Lifecycle ACTIVE is not drive enable and does not approve a physical profile.
class DgbotSystem : public hardware_interface::SystemInterface
{
public:
  hardware_interface::CallbackReturn on_init(
    const hardware_interface::HardwareComponentInterfaceParams &) override;
  hardware_interface::CallbackReturn on_configure(const rclcpp_lifecycle::State &) override;
  hardware_interface::CallbackReturn on_activate(const rclcpp_lifecycle::State &) override;
  hardware_interface::CallbackReturn on_deactivate(const rclcpp_lifecycle::State &) override;
  hardware_interface::CallbackReturn on_cleanup(const rclcpp_lifecycle::State &) override;
  hardware_interface::CallbackReturn on_shutdown(const rclcpp_lifecycle::State &) override;
  hardware_interface::CallbackReturn on_error(const rclcpp_lifecycle::State &) override;
  hardware_interface::return_type read(const rclcpp::Time &, const rclcpp::Duration &) override;
  hardware_interface::return_type write(const rclcpp::Time &, const rclcpp::Duration &) override;
  hardware_interface::return_type prepare_command_mode_switch(
    const std::vector<std::string> &, const std::vector<std::string> &) override;
private:
  void release();
  traction::Policy policy_;
  std::shared_ptr<traction::Worker> worker_;
  std::atomic<bool> active_{false};
  traction::Time acquired_{};
  std::array<hardware_interface::StateInterface::SharedPtr, 4> positions_, velocities_;
  std::array<hardware_interface::CommandInterface::SharedPtr, 4> commands_;
  rclcpp::Publisher<diagnostic_msgs::msg::DiagnosticArray>::SharedPtr diagnostics_;
  rclcpp::Service<std_srvs::srv::SetBool>::SharedPtr enable_;
  rclcpp::TimerBase::SharedPtr timer_;
};
}  // namespace dgbot_hardware
