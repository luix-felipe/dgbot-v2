#include <algorithm>
#include <cstddef>
#include <cstdint>

#include "dgbot_sensors/olei_packet.hpp"

// Adaptador para a ferramenta de bancada; sem socket ou dependência do ROS.
extern "C" int olei_bench_decode(
  const std::uint8_t * payload, std::size_t length,
  std::uint16_t * angles, std::uint32_t * distances) noexcept
{
  namespace olei = dgbot_sensors::olei;
  olei::Packet packet;
  if (olei::decode_v2_packet(payload, length, packet) != olei::DecodeError::none) {
    return -1;
  }
  constexpr char model[] = "LR-1BS5";
  if (!std::equal(model, model + sizeof(model), packet.model_code.begin()) ||
    packet.counterclockwise || packet.device_error_flags != 0 ||
    packet.rotation_rate_raw == 0)
  {
    return -2;
  }
  int count = 0;
  for (const auto & ray : packet.blocks) {
    if (ray) {
      angles[count] = ray->angle_centidegrees;
      distances[count] = ray->distance_mm;
      ++count;
    }
  }
  return count;
}
