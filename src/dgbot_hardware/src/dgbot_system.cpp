#include "dgbot_hardware/dgbot_system.hpp"
#include "hardware_interface/types/hardware_interface_type_values.hpp"
#include "rclcpp/rclcpp.hpp"
#include "pluginlib/class_list_macros.hpp"

namespace dgbot_hardware
{

hardware_interface::CallbackReturn DgbotSystemHardware::on_init(
  const hardware_interface::HardwareInfo & info)
{
  if (hardware_interface::SystemInterface::on_init(info) !=
    hardware_interface::CallbackReturn::SUCCESS)
  {
    return hardware_interface::CallbackReturn::ERROR;
  }

  // AUDITORIA DE SEGURANÇA: Dimensionamento estático de memória.
  // Evita re-alocação (push_back) no tempo real.
  hw_positions_.resize(info_.joints.size(), 0.0);
  hw_velocities_.resize(info_.joints.size(), 0.0);
  hw_commands_.resize(info_.joints.size(), 0.0);

  return hardware_interface::CallbackReturn::SUCCESS;
}

std::vector<hardware_interface::StateInterface> DgbotSystemHardware::export_state_interfaces()
{
  std::vector<hardware_interface::StateInterface> state_interfaces;
  // Expõe a leitura de Posição e Velocidade para o ROS 2
  for (uint i = 0; i < info_.joints.size(); i++) {
    state_interfaces.emplace_back(hardware_interface::StateInterface(
      info_.joints[i].name, hardware_interface::HW_IF_POSITION, &hw_positions_[i]));
    state_interfaces.emplace_back(hardware_interface::StateInterface(
      info_.joints[i].name, hardware_interface::HW_IF_VELOCITY, &hw_velocities_[i]));
  }
  return state_interfaces;
}

std::vector<hardware_interface::CommandInterface> DgbotSystemHardware::export_command_interfaces()
{
  std::vector<hardware_interface::CommandInterface> command_interfaces;
  // Permite que o ROS 2 grave comandos de velocidade no vetor hw_commands_
  for (uint i = 0; i < info_.joints.size(); i++) {
    command_interfaces.emplace_back(hardware_interface::CommandInterface(
      info_.joints[i].name, hardware_interface::HW_IF_VELOCITY, &hw_commands_[i]));
  }
  return command_interfaces;
}

hardware_interface::return_type DgbotSystemHardware::read(
  const rclcpp::Time & /*time*/, const rclcpp::Duration & period)
{
  // Aplicação da Equação Cinemática (Odometria Simulada)
  double dt = period.seconds();
  for (uint i = 0; i < hw_commands_.size(); i++) {
    // A velocidade lida do encoder virtual se iguala ao comando enviado
    hw_velocities_[i] = hw_commands_[i];

    // Integração de Euler: Posição Atual = Posição Anterior + (Velocidade * Tempo)
    hw_positions_[i] = hw_positions_[i] + (hw_velocities_[i] * dt);
  }
  return hardware_interface::return_type::OK;
}

hardware_interface::return_type DgbotSystemHardware::write(
  const rclcpp::Time & /*time*/, const rclcpp::Duration & /*period*/)
{
  // MOCK HARDWARE: Em hardware físico real (como ESP32/Motores Passo),
  // aqui você transmitiria os dados de hw_commands_ via Serial (UART, SPI, CAN).
  // No mock, não há nada a fazer, o comando é lido diretamente na função read().
  return hardware_interface::return_type::OK;
}

}  // namespace dgbot_hardware

// Assinatura do Pluginlib (Obrigatório para carregamento dinâmico no ROS 2)
PLUGINLIB_EXPORT_CLASS(dgbot_hardware::DgbotSystemHardware, hardware_interface::SystemInterface)
