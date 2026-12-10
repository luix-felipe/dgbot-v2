#include "dgbot_sensors/olei_packet.hpp"

#include <algorithm>

namespace dgbot_sensors::olei
{
namespace
{
// Layout from OLEI CPEN-1F/1BS-202012 (v2.0), also recorded in DGBOT history.
constexpr std::size_t header_size = 40;
constexpr std::size_t block_size = 8;
constexpr std::uint32_t identifier = 0xFEF0010FU;
constexpr std::uint16_t protocol_version = 0x0200;
constexpr std::uint32_t milliseconds_per_day = 86'400'000;
constexpr std::uint16_t invalid_block_angle = 0xFF00;
constexpr std::uint16_t full_turn_centidegrees = 36'000;
static_assert(header_size + blocks_per_packet * block_size == packet_size);

std::uint16_t read_u16_le(const std::uint8_t * bytes) noexcept
{
  return static_cast<std::uint16_t>(bytes[0] | (static_cast<unsigned>(bytes[1]) << 8));
}

std::uint32_t read_u32_le(const std::uint8_t * bytes) noexcept
{
  return static_cast<std::uint32_t>(read_u16_le(bytes)) |
         (static_cast<std::uint32_t>(read_u16_le(bytes + 2)) << 16);
}
}  // namespace

DecodeError decode_v2_packet(
  const std::uint8_t * bytes, std::size_t size, Packet & output) noexcept
{
  if (bytes == nullptr || size != packet_size) {
    return DecodeError::invalid_buffer;
  }
  if (read_u32_le(bytes) != identifier) {
    return DecodeError::invalid_identifier;
  }
  if (read_u16_le(bytes + 4) != protocol_version) {
    return DecodeError::unsupported_version;
  }
  if (bytes[6] == 0) {
    return DecodeError::invalid_distance_scale;
  }

  Packet packet;
  packet.distance_scale_mm = bytes[6];
  std::copy_n(bytes + 10, packet.model_code.size(), packet.model_code.begin());
  packet.hardware_version = read_u16_le(bytes + 24);
  packet.software_version = read_u16_le(bytes + 26);
  packet.device_time_ms = read_u32_le(bytes + 28);
  if (packet.device_time_ms >= milliseconds_per_day) {
    return DecodeError::invalid_device_time;
  }
  const auto motor_info = read_u16_le(bytes + 32);
  packet.counterclockwise = (motor_info & 0x8000) != 0;
  packet.rotation_rate_raw = motor_info & 0x7FFF;
  packet.device_error_flags = bytes[35];

  for (std::size_t i = 0; i < packet.blocks.size(); ++i) {
    const auto * block = bytes + header_size + i * block_size;
    const auto angle = read_u16_le(block);
    if (angle >= invalid_block_angle) {
      continue;
    }
    if (angle >= full_turn_centidegrees) {
      return DecodeError::invalid_angle;
    }
    packet.blocks[i] = Ray{
      angle,
      static_cast<std::uint32_t>(read_u16_le(block + 2)) * packet.distance_scale_mm,
      read_u16_le(block + 4),
    };
  }

  output = packet;
  return DecodeError::none;
}
}  // namespace dgbot_sensors::olei
