#ifndef DGBOT_SENSORS__OLEI_PACKET_HPP_
#define DGBOT_SENSORS__OLEI_PACKET_HPP_

#include <array>
#include <cstddef>
#include <cstdint>
#include <optional>

namespace dgbot_sensors::olei
{
inline constexpr std::size_t packet_size = 1240;
inline constexpr std::size_t blocks_per_packet = 150;

struct Ray
{
  std::uint16_t angle_centidegrees;
  std::uint32_t distance_mm;
  std::uint16_t intensity;
};

struct Packet
{
  // A device clock value, not a ROS timestamp. Preserve it through decoding.
  std::uint32_t device_time_ms{};
  std::array<std::uint8_t, 12> model_code{};
  std::uint16_t hardware_version{};
  std::uint16_t software_version{};
  std::uint16_t rotation_rate_raw{};
  bool counterclockwise{};
  std::uint8_t distance_scale_mm{};
  std::uint8_t device_error_flags{};
  // Empty blocks are padding/invalid on the wire, not rays without a return.
  std::array<std::optional<Ray>, blocks_per_packet> blocks{};
};

enum class DecodeError
{
  none,
  invalid_buffer,
  invalid_identifier,
  unsupported_version,
  invalid_distance_scale,
  invalid_device_time,
  invalid_angle,
};

// Decode one LR-1F/LR-1BS v2 reference datagram. Keep output intact on failure.
// A decoded packet is structural evidence only. It can still report device faults.
[[nodiscard]] DecodeError decode_v2_packet(
  const std::uint8_t * bytes, std::size_t size, Packet & output) noexcept;
}  // namespace dgbot_sensors::olei

#endif  // DGBOT_SENSORS__OLEI_PACKET_HPP_
