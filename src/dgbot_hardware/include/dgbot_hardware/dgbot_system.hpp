#ifndef DGBOT_HARDWARE__DGBOT_SYSTEM_HPP_
#define DGBOT_HARDWARE__DGBOT_SYSTEM_HPP_

#include <memory>
#include <string>
#include <vector>

// Bibliotecas do núcleo do ros2_control
#include "hardware_interface/handle.hpp"
#include "hardware_interface/hardware_info.hpp"
#include "hardware_interface/system_interface.hpp"
#include "hardware_interface/types/hardware_interface_return_values.hpp"
#include "rclcpp/macros.hpp"
#include "rclcpp_lifecycle/node_interfaces/lifecycle_node_interface.hpp"
#include "rclcpp_lifecycle/state.hpp"

namespace dgbot_hardware
{
class DgbotSystemHardware : public hardware_interface::SystemInterface
{
public:
  RCLCPP_SHARED_PTR_DEFINITIONS(DgbotSystemHardware)

  // Método de alocação de memória e validação do URDF
  hardware_interface::CallbackReturn on_init(
    const hardware_interface::HardwareInfo & info) override;

  // Exposição dos ponteiros de leitura (Posição e Velocidade)
  std::vector<hardware_interface::StateInterface> export_state_interfaces() override;

  // Exposição dos ponteiros de escrita (Velocidade)
  std::vector<hardware_interface::CommandInterface> export_command_interfaces() override;

  // Malha de Leitura (100 Hz)
  hardware_interface::return_type read(
    const rclcpp::Time & time, const rclcpp::Duration & period) override;

  // Malha de Escrita (100 Hz)
  hardware_interface::return_type write(
    const rclcpp::Time & time, const rclcpp::Duration & period) override;

private:
  // Estruturas de dados pré-alocadas (Para os 4 motores)
  // Segurança C++: O tamanho será travado no on_init() para evitar memory leaks
  std::vector<double> hw_commands_;   // Guarda o comando alvo de velocidade
  std::vector<double> hw_positions_;  // Guarda o estado atual de posição
  std::vector<double> hw_velocities_; // Guarda o estado atual de velocidade
};

}  // namespace dgbot_hardware

#endif  // DGBOT_HARDWARE__DGBOT_SYSTEM_HPP_
