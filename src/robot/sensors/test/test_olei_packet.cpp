#include "dgbot_sensors/olei_packet.hpp"

#include <gtest/gtest.h>

namespace
{
namespace olei = dgbot_sensors::olei;
using Bytes = std::array<std::uint8_t, 1240>;

void write_u16(Bytes & bytes, std::size_t offset, std::uint16_t value)
{
  bytes[offset] = static_cast<std::uint8_t>(value);
  bytes[offset + 1] = static_cast<std::uint8_t>(value >> 8);
}

void write_time(Bytes & bytes, std::uint32_t milliseconds)
{
  write_u16(bytes, 28, static_cast<std::uint16_t>(milliseconds));
  write_u16(bytes, 30, static_cast<std::uint16_t>(milliseconds >> 16));
}

void write_block(
  Bytes & bytes, std::size_t index, std::uint16_t angle, std::uint16_t distance,
  std::uint16_t intensity)
{
  const auto offset = 40 + 8 * index;
  write_u16(bytes, offset, angle);
  write_u16(bytes, offset + 2, distance);
  write_u16(bytes, offset + 4, intensity);
}

Bytes datagram()
{
  Bytes bytes{0x0F, 0x01, 0xF0, 0xFE, 0x00, 0x02, 2};
  for (std::size_t i = 0; i < 150; ++i) {
    write_block(bytes, i, 0xFF00, 0, 0);
  }
  return bytes;
}
}  // namespace

TEST(OleiPacket, DecodesHeaderAndFirstAndLastBlocks)
{
  auto bytes = datagram();
  bytes[10] = 'L';
  bytes[11] = 'R';
  bytes[21] = 'X';
  bytes[35] = 0x05;
  write_u16(bytes, 24, 0x1234);
  write_u16(bytes, 26, 0x5678);
  write_time(bytes, 0x01234567);
  write_u16(bytes, 32, 0x812C);
  write_block(bytes, 0, 0, 0x0123, 0xFEDC);
  write_block(bytes, 149, 35999, 500, 300);

  olei::Packet packet;
  ASSERT_EQ(olei::decode_v2_packet(bytes.data(), bytes.size(), packet), olei::DecodeError::none);
  EXPECT_EQ(packet.model_code.front(), 'L');
  EXPECT_EQ(packet.model_code[1], 'R');
  EXPECT_EQ(packet.model_code.back(), 'X');
  EXPECT_EQ(packet.hardware_version, 0x1234);
  EXPECT_EQ(packet.software_version, 0x5678);
  EXPECT_EQ(packet.device_time_ms, 0x01234567U);
  EXPECT_EQ(packet.distance_scale_mm, 2);
  EXPECT_EQ(packet.rotation_rate_raw, 300);
  EXPECT_TRUE(packet.counterclockwise);
  EXPECT_EQ(packet.device_error_flags, 0x05);

  ASSERT_TRUE(packet.blocks.front());
  EXPECT_EQ(packet.blocks.front()->angle_centidegrees, 0);
  EXPECT_EQ(packet.blocks.front()->distance_mm, 582U);
  EXPECT_EQ(packet.blocks.front()->intensity, 0xFEDC);
  EXPECT_FALSE(packet.blocks[1]);
  ASSERT_TRUE(packet.blocks.back());
  EXPECT_EQ(packet.blocks.back()->angle_centidegrees, 35999);
  EXPECT_EQ(packet.blocks.back()->distance_mm, 1000U);
  EXPECT_EQ(packet.blocks.back()->intensity, 300);
}

TEST(OleiPacket, DistinguishesInvalidBlockFromPresentZeroDistance)
{
  auto bytes = datagram();
  write_block(bytes, 0, 0xFFFF, 123, 7);
  write_block(bytes, 1, 18000, 0, 1);
  olei::Packet packet;
  ASSERT_EQ(olei::decode_v2_packet(bytes.data(), bytes.size(), packet), olei::DecodeError::none);
  EXPECT_FALSE(packet.blocks[0]);
  ASSERT_TRUE(packet.blocks[1]);
  EXPECT_EQ(packet.blocks[1]->distance_mm, 0U);
  EXPECT_FALSE(packet.counterclockwise);
}

TEST(OleiPacket, ExpandsWideDistanceWithoutOverflow)
{
  auto bytes = datagram();
  bytes[6] = 255;
  write_block(bytes, 0, 1, 65535, 0);
  olei::Packet packet;
  ASSERT_EQ(olei::decode_v2_packet(bytes.data(), bytes.size(), packet), olei::DecodeError::none);
  ASSERT_TRUE(packet.blocks[0]);
  EXPECT_EQ(packet.blocks[0]->distance_mm, 16'711'425U);
}

TEST(OleiPacket, RejectsNullTruncatedAndOversizedDatagrams)
{
  auto bytes = datagram();
  std::array<std::uint8_t, 1241> oversized{};
  olei::Packet packet;
  EXPECT_EQ(olei::decode_v2_packet(nullptr, bytes.size(), packet),
    olei::DecodeError::invalid_buffer);
  EXPECT_EQ(olei::decode_v2_packet(bytes.data(), bytes.size() - 1, packet),
    olei::DecodeError::invalid_buffer);
  EXPECT_EQ(olei::decode_v2_packet(oversized.data(), oversized.size(), packet),
    olei::DecodeError::invalid_buffer);
}

TEST(OleiPacket, RejectsWrongIdentifier)
{
  auto bytes = datagram();
  bytes[0] = 0;
  olei::Packet packet;
  EXPECT_EQ(olei::decode_v2_packet(bytes.data(), bytes.size(), packet),
    olei::DecodeError::invalid_identifier);
}

TEST(OleiPacket, RejectsUnsupportedVersion)
{
  auto bytes = datagram();
  write_u16(bytes, 4, 0x0300);
  olei::Packet packet;
  EXPECT_EQ(olei::decode_v2_packet(bytes.data(), bytes.size(), packet),
    olei::DecodeError::unsupported_version);
}

TEST(OleiPacket, RejectsZeroDistanceScale)
{
  auto bytes = datagram();
  bytes[6] = 0;
  olei::Packet packet;
  EXPECT_EQ(olei::decode_v2_packet(bytes.data(), bytes.size(), packet),
    olei::DecodeError::invalid_distance_scale);
}

TEST(OleiPacket, ValidatesTheDeviceDayClock)
{
  auto bytes = datagram();
  olei::Packet packet;
  ASSERT_EQ(olei::decode_v2_packet(bytes.data(), bytes.size(), packet), olei::DecodeError::none);
  EXPECT_EQ(packet.device_time_ms, 0U);
  write_time(bytes, 86'399'999);
  ASSERT_EQ(olei::decode_v2_packet(bytes.data(), bytes.size(), packet), olei::DecodeError::none);
  EXPECT_EQ(packet.device_time_ms, 86'399'999U);
  write_time(bytes, 86'400'000);
  EXPECT_EQ(olei::decode_v2_packet(bytes.data(), bytes.size(), packet),
    olei::DecodeError::invalid_device_time);
}

TEST(OleiPacket, RejectsOutOfTurnAnglesWithoutReturningPartialData)
{
  auto bytes = datagram();
  write_block(bytes, 0, 100, 25, 1);
  olei::Packet packet;
  ASSERT_EQ(olei::decode_v2_packet(bytes.data(), bytes.size(), packet), olei::DecodeError::none);
  write_block(bytes, 0, 200, 50, 2);
  write_block(bytes, 149, 36000, 1, 1);
  EXPECT_EQ(olei::decode_v2_packet(bytes.data(), bytes.size(), packet),
    olei::DecodeError::invalid_angle);
  ASSERT_TRUE(packet.blocks[0]);
  EXPECT_EQ(packet.blocks[0]->angle_centidegrees, 100);
  EXPECT_FALSE(packet.blocks[149]);
}
