#include "dgbot_hardware/dgbot_system.hpp"

#include <algorithm>
#include <cmath>
#include <limits>
#include <set>
#include <pluginlib/class_list_macros.hpp>

namespace dgbot_hardware
{
using hardware_interface::CallbackReturn;
using hardware_interface::return_type;
CallbackReturn DgbotSystem::on_init(const hardware_interface::HardwareComponentInterfaceParams & params)
{
  if (SystemInterface::on_init(params) != CallbackReturn::SUCCESS) {return CallbackReturn::ERROR;}
  try {
    const auto & info = params.hardware_info;
    if (info.hardware_parameters.size() != 1 || !info.hardware_parameters.count("policy_file") ||
      info.joints.size() != 4 || !info.sensors.empty() || !info.gpios.empty() || info.is_async)
    {throw std::runtime_error("Expected four coupled wheels, policy_file only, worker-owned synchronous exchange");}
    std::set<std::string> names;
    for (const auto & joint : info.joints) {
      std::set<std::string> states;
      for (const auto & state : joint.state_interfaces) {states.insert(state.name);}
      if (!names.insert(joint.name).second || joint.command_interfaces.size() != 1 ||
        joint.command_interfaces.front().name != "velocity" || joint.state_interfaces.size() != 2 ||
        states != std::set<std::string>{"position", "velocity"})
      {throw std::runtime_error("Wheel interfaces must be velocity command and measured position/velocity");}
    }
    if (names != std::set<std::string>(traction::joints.begin(), traction::joints.end())) {
      throw std::runtime_error("Wheel joint names do not match DGBOT contract");
    }
    policy_ = traction::load_policy(info.hardware_parameters.at("policy_file"));
  } catch (const std::exception & error) {
    RCLCPP_ERROR(get_logger(), "Traction initialization denied: %s", error.what());
    return CallbackReturn::ERROR;
  }
  return CallbackReturn::SUCCESS;
}
CallbackReturn DgbotSystem::on_configure(const rclcpp_lifecycle::State &)
{
  release();
  try {
    for (std::size_t i = 0; i < 4; ++i) {
      const std::string joint = traction::joints[i];
      positions_[i] = get_state_interface_handle(joint + "/position");
      velocities_[i] = get_state_interface_handle(joint + "/velocity");
      commands_[i] = get_command_interface_handle(joint + "/velocity");
      (void)positions_[i]->set_value(std::numeric_limits<double>::quiet_NaN(), false);
      (void)velocities_[i]->set_value(std::numeric_limits<double>::quiet_NaN(), false);
      (void)commands_[i]->set_value(0.0, false);
    }
    auto worker = std::make_shared<traction::Worker>(policy_);
    std::atomic_store(&worker_, worker);
    if (!worker->start()) {throw std::runtime_error(worker->reason());}
    const auto node = get_node();
    if (!node) {throw std::runtime_error("Managed hardware node required for diagnostics and explicit enable");}
    diagnostics_ = node->create_publisher<diagnostic_msgs::msg::DiagnosticArray>("/drive/status", 10);
    enable_ = node->create_service<std_srvs::srv::SetBool>("/drive/set_enabled",
      [this](const std_srvs::srv::SetBool::Request::SharedPtr request,
      std_srvs::srv::SetBool::Response::SharedPtr response) {
        const auto worker = std::atomic_load(&worker_);
        response->success = worker && (!request->data || active_) && worker->set_enabled(request->data);
        response->message = response->success ? "Synthetic application ACK confirmed; not physical acceptance" :
          "Enable/inhibit not confirmed; no automatic recovery";
      });
    const auto publisher = diagnostics_;
    const double feedback_timeout = policy_.feedback_timeout;
    timer_ = node->create_wall_timer(std::chrono::milliseconds(100), [worker, node, publisher, feedback_timeout] {
        traction::Snapshot snapshot;
        if (!worker || !worker->snapshot(snapshot)) {return;}
        diagnostic_msgs::msg::DiagnosticArray message;
        message.header.stamp = node->now();
        diagnostic_msgs::msg::DiagnosticStatus status;
        const double age = std::chrono::duration<double>(traction::Clock::now() - snapshot.acquired).count();
        status.name = "dgbot_hardware/traction"; status.hardware_id = "synthetic-only";
        status.level = snapshot.state == traction::State::fault || !snapshot.valid ||
          age > feedback_timeout ? diagnostic_msgs::msg::DiagnosticStatus::ERROR :
          snapshot.state == traction::State::armed ? diagnostic_msgs::msg::DiagnosticStatus::OK :
          diagnostic_msgs::msg::DiagnosticStatus::WARN;
        status.message = worker->reason();
        auto add = [&status](const std::string & key, const std::string & value) {
            diagnostic_msgs::msg::KeyValue item; item.key = key; item.value = value;
            status.values.push_back(item);
          };
        add("backend", "synthetic_tcp"); add("state", traction::name(snapshot.state));
        add("session", std::to_string(snapshot.session)); add("ack", std::to_string(snapshot.ack));
        add("feedback_age", std::to_string(age)); add("physical_release", "false");
        message.status.push_back(status); publisher->publish(message);
      });
    return CallbackReturn::SUCCESS;
  } catch (const std::exception & error) {
    RCLCPP_ERROR(get_logger(), "Traction configure failed: %s", error.what());
    release(); return CallbackReturn::ERROR;
  }
}
CallbackReturn DgbotSystem::on_activate(const rclcpp_lifecycle::State &)
{
  const auto worker = std::atomic_load(&worker_); traction::Snapshot snapshot;
  if (!worker || !worker->snapshot(snapshot) || !snapshot.valid || snapshot.state != traction::State::ready) {
    return CallbackReturn::ERROR;
  }
  acquired_ = snapshot.acquired;
  for (auto & command : commands_) {
    if (!command->set_value(0.0, false)) {worker->inhibit(); return CallbackReturn::ERROR;}
  }
  active_ = true;  // Does NOT arm: enable requires service, fresh zero and application ACK.
  return CallbackReturn::SUCCESS;
}
CallbackReturn DgbotSystem::on_deactivate(const rclcpp_lifecycle::State &)
{
  active_ = false;
  const auto worker = std::atomic_load(&worker_);
  const bool acknowledged = worker && worker->set_enabled(false);
  if (!acknowledged && worker) {worker->inhibit();}
  return acknowledged ? CallbackReturn::SUCCESS : CallbackReturn::ERROR;
}
void DgbotSystem::release()
{
  active_ = false; timer_.reset(); enable_.reset();
  auto worker = std::atomic_exchange(&worker_, std::shared_ptr<traction::Worker>{});
  if (worker) {worker->stop();}
  diagnostics_.reset();
}
CallbackReturn DgbotSystem::on_cleanup(const rclcpp_lifecycle::State &)
{release(); return CallbackReturn::SUCCESS;}
CallbackReturn DgbotSystem::on_shutdown(const rclcpp_lifecycle::State & state)
{
  const auto worker = std::atomic_load(&worker_);
  const auto result = worker ? on_deactivate(state) : CallbackReturn::SUCCESS;
  release(); return result;
}
CallbackReturn DgbotSystem::on_error(const rclcpp_lifecycle::State &)
{
  active_ = false;
  const auto worker = std::atomic_load(&worker_);
  if (worker) {worker->inhibit(); worker->stop();}
  // Keep publishing the latched fault while unconfigured. Otherwise the last
  // healthy diagnostic would outlive a read/write failure at the ROS boundary.
  // SUCCESS means lifecycle error handling, NOT confirmation of physical stop.
  return CallbackReturn::SUCCESS;
}
return_type DgbotSystem::read(const rclcpp::Time &, const rclcpp::Duration &)
{
  const auto worker = std::atomic_load(&worker_); traction::Snapshot snapshot;
  if (!worker) {return return_type::ERROR;}
  if (!worker->snapshot(snapshot)) {
    // Contention cannot present an arbitrarily old cached sample as valid.
    if (std::chrono::duration<double>(traction::Clock::now() - acquired_).count() > policy_.feedback_timeout) {
      worker->inhibit(); return return_type::ERROR;
    }
    return return_type::OK;
  }
  if (!snapshot.valid || snapshot.state == traction::State::fault ||
    std::chrono::duration<double>(traction::Clock::now() - snapshot.acquired).count() > policy_.feedback_timeout)
  {worker->inhibit(); return return_type::ERROR;}
  acquired_ = snapshot.acquired;
  for (std::size_t i = 0; i < 4; ++i) {
    if (!positions_[i]->set_value(snapshot.position[i], false) ||
      !velocities_[i]->set_value(snapshot.velocity[i], false)) {worker->inhibit(); return return_type::ERROR;}
  }
  return return_type::OK;
}
return_type DgbotSystem::write(const rclcpp::Time &, const rclcpp::Duration &)
{
  const auto worker = std::atomic_load(&worker_);
  if (!worker) {return return_type::ERROR;}
  if (!active_) {return return_type::OK;}
  traction::Wheels wheels{};
  for (std::size_t i = 0; i < 4; ++i) {
    if (!commands_[i]->get_value(wheels[i], false) || !std::isfinite(wheels[i]) ||
      std::abs(wheels[i]) > policy_.axes[i].max_velocity)
    {worker->inhibit(); return return_type::ERROR;}
  }
  // Contention drops this generation; it never refreshes the command deadline.
  (void)worker->offer(wheels, traction::Clock::now());
  return return_type::OK;
}
return_type DgbotSystem::prepare_command_mode_switch(
  const std::vector<std::string> & start, const std::vector<std::string> & stop)
{
  for (const auto * list : {&start, &stop}) {
    std::set<std::string> matching;
    for (const auto & entry : *list) {
      for (const auto * joint : traction::joints) {
        if (entry.rfind(std::string(joint) + "/", 0) == 0) {
          if (entry != std::string(joint) + "/velocity" || !matching.insert(entry).second) {
            return return_type::ERROR;
          }
        }
      }
    }
    if (!matching.empty() && matching.size() != 4) {return return_type::ERROR;}
  }
  return return_type::OK;
}
}  // namespace dgbot_hardware

PLUGINLIB_EXPORT_CLASS(dgbot_hardware::DgbotSystem, hardware_interface::SystemInterface)
