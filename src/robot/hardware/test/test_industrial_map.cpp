#include "dgbot_hardware/industrial.hpp"
#include <gtest/gtest.h>
#include <algorithm>
#include <limits>
#include <set>

using namespace dgbot_hardware::industrial;

static YAML::Node fixture() {return YAML::LoadFile(INDUSTRIAL_TEST_MAP);}
static Field typed(const std::string & type)
{
  auto map = parse_map(fixture());
  auto field = map.fields.front();
  field.type = type; field.words = type == "u16" || type == "i16" ? 1 : 2;
  field.minimum = -1e20; field.maximum = 1e20; return field;
}

TEST(IndustrialMap, FixtureIsExplicitlySyntheticAndComplete)
{
  const auto map = load_map(INDUSTRIAL_TEST_MAP);
  EXPECT_EQ(map.kind, "synthetic"); EXPECT_FALSE(map.approved);
  EXPECT_EQ(map.fields.size(), 19u); EXPECT_EQ(map.blocks.size(), 6u);
}
TEST(IndustrialMap, BatchesNeverIncludeAnUnknownRegister)
{
  const auto map = parse_map(fixture());
  for (const auto & block : map.blocks) {
    EXPECT_LE(block.words, 125);
    for (int address = block.address; address < block.address + block.words; ++address) {
      EXPECT_TRUE(std::any_of(map.fields.begin(), map.fields.end(), [&](const auto & field) {
          return field.function == block.function && address >= field.address && address < field.address + field.words;
        }));
    }
  }
}
TEST(IndustrialMap, UnknownOrDuplicateKeysFail)
{
  auto node = fixture(); node["allow_writes"] = true;
  EXPECT_THROW(parse_map(node), std::exception);
  node = fixture(); node.remove("schema_version"); EXPECT_THROW(parse_map(node), std::exception);
  node = fixture(); node["fields"][0]["name"] = node["fields"][1]["name"].as<std::string>();
  EXPECT_THROW(parse_map(node), std::exception);
  node = fixture(); node["fields"][0]["extra"] = 1; EXPECT_THROW(parse_map(node), std::exception);
  EXPECT_THROW(parse_map(YAML::Load("kind: synthetic\nkind: physical")), std::exception);
}
TEST(IndustrialMap, EveryComponentMustHaveItsStatusRoles)
{
  auto node = fixture(); node["fields"][0]["role"] = "telemetry";
  EXPECT_THROW(parse_map(node), std::exception);
  node = fixture(); node["fields"][2]["component"] = "rear_right";
  EXPECT_THROW(parse_map(node), std::exception);
}
TEST(IndustrialMap, NoUnreviewedPhysicalMapOrPromotedSyntheticMap)
{
  auto node = fixture(); node["kind"] = "physical";
  EXPECT_THROW(parse_map(node), std::exception);
  node = fixture(); node["evidence"]["approved"] = true;
  EXPECT_THROW(parse_map(node), std::exception);
}
TEST(IndustrialMap, WriteAndCombinedReadWriteFunctionsAreRejected)
{
  for (const int code : {1, 2, 5, 6, 15, 16, 22, 23, 43}) {
    auto node = fixture(); node["fields"][0]["function"] = code;
    EXPECT_THROW(parse_map(node), std::exception) << code;
  }
  auto node = fixture(); node["read_only"] = false; EXPECT_THROW(parse_map(node), std::exception);
  node = fixture(); node["fields"][0]["access"] = "read_write"; EXPECT_THROW(parse_map(node), std::exception);
  node = fixture(); node["fields"][0]["read_side_effects"] = "clear_on_read";
  EXPECT_THROW(parse_map(node), std::exception);
}
TEST(IndustrialMap, AddressAndRepresentationValidation)
{
  for (const auto & pair : std::vector<std::pair<std::string, std::string>>{
      {"address", "-1"}, {"address", "65536"}, {"address", "2147483647"}, {"type", "u64"}, {"bit", "16"},
      {"byte_order", "native"}, {"word_order", "native"}, {"scale", "0"},
      {"scale", ".nan"}, {"offset", ".inf"}, {"min", "100000"}})
  {
    auto node = fixture(); node["fields"][0][pair.first] = YAML::Load(pair.second);
    EXPECT_THROW(parse_map(node), std::exception) << pair.first << ":" << pair.second;
  }
}
TEST(IndustrialMap, InvalidRolesAndUnitsFail)
{
  auto node = fixture(); node["fields"][0]["role"] = "enable"; EXPECT_THROW(parse_map(node), std::exception);
  node = fixture(); node["fields"][0]["component"] = "axis5"; EXPECT_THROW(parse_map(node), std::exception);
  node = fixture(); node["fields"][0]["unit"] = ""; EXPECT_THROW(parse_map(node), std::exception);
}
TEST(IndustrialMap, DecodeUnsignedAndSignedBoundaries)
{
  EXPECT_DOUBLE_EQ(decode(typed("u16"), {0xffff}), 65535);
  EXPECT_DOUBLE_EQ(decode(typed("i16"), {0x8000}), -32768);
  EXPECT_DOUBLE_EQ(decode(typed("i16"), {0x7fff}), 32767);
  EXPECT_DOUBLE_EQ(decode(typed("u32"), {0xffff, 0xffff}), 4294967295.0);
  EXPECT_DOUBLE_EQ(decode(typed("i32"), {0x8000, 0}), -2147483648.0);
  EXPECT_DOUBLE_EQ(decode(typed("i32"), {0xffff, 0xffff}), -1);
}
TEST(IndustrialMap, GlobalLayoutCannotBeInvalidEvenWithOverrides)
{
  auto node = fixture(); node["byte_order"] = "native";
  for (auto field : node["fields"]) {field["byte_order"] = "big_endian";}
  EXPECT_THROW(parse_map(node), std::exception);
}
TEST(IndustrialMap, FaultBitHasExplicitPositionAndBooleanRange)
{
  auto node = fixture(); node["fields"][3]["bit"] = 3; node["fields"][3]["max"] = 1;
  auto field = parse_map(node).fields[3];
  EXPECT_DOUBLE_EQ(decode(field, {8}), 1); EXPECT_DOUBLE_EQ(decode(field, {0}), 0);
  node["fields"][3]["max"] = 65535; EXPECT_THROW(parse_map(node), std::exception);
}
TEST(IndustrialMap, DecodeFloatAndExplicitByteWordOrders)
{
  auto field = typed("f32"); EXPECT_DOUBLE_EQ(decode(field, {0x41c4, 0}), 24.5);
  field.word_order = "lsw_first"; EXPECT_DOUBLE_EQ(decode(field, {0, 0x41c4}), 24.5);
  field.byte_order = "little_endian"; EXPECT_DOUBLE_EQ(decode(field, {0, 0xc441}), 24.5);
  field.word_order = "msw_first"; EXPECT_DOUBLE_EQ(decode(field, {0xc441, 0}), 24.5);
}
TEST(IndustrialMap, DecodeBitScaleAndOffset)
{
  auto field = typed("u16"); field.bit = 3;
  EXPECT_DOUBLE_EQ(decode(field, {0x18}), 1); EXPECT_DOUBLE_EQ(decode(field, {0x10}), 0);
  field = typed("i16"); field.scale = 0.01; field.offset = 1;
  EXPECT_DOUBLE_EQ(decode(field, {0xff83}), -0.25);
}
TEST(IndustrialMap, InvalidWordsNanInfinityAndRangeNeverBecomeZero)
{
  EXPECT_THROW(decode(typed("u32"), {1}), std::exception);
  EXPECT_THROW(decode(typed("f32"), {0x7fc0, 0}), std::exception);
  EXPECT_THROW(decode(typed("f32"), {0x7f80, 0}), std::exception);
  auto field = typed("i16"); field.minimum = -5; field.maximum = 5;
  EXPECT_THROW(decode(field, {6}), std::exception);
}
TEST(IndustrialMap, EndpointDoesNotFallBackToAnotherModeOrMap)
{
  auto map = parse_map(fixture()); TcpSettings settings{"mock_tcp", "127.0.0.1", 15020, 1, 0.1, false};
  EXPECT_NO_THROW(validate_endpoint(settings, map));
  settings.host = "localhost"; EXPECT_THROW(validate_endpoint(settings, map), std::exception);
  settings.host = "192.0.2.1"; EXPECT_THROW(validate_endpoint(settings, map), std::exception);
  settings.host = "127.0.0.1"; settings.allow_physical_reads = true;
  EXPECT_THROW(validate_endpoint(settings, map), std::exception);
  settings.mode = "physical_tcp"; EXPECT_THROW(validate_endpoint(settings, map), std::exception);
  settings.mode = "real"; EXPECT_THROW(validate_endpoint(settings, map), std::exception);
}
TEST(IndustrialMap, PhysicalRequiresApprovedMapAndExplicitAuthorization)
{
  auto node = fixture(); node["kind"] = "physical"; node["evidence"]["approved"] = true;
  auto map = parse_map(node);
  TcpSettings settings{"physical_tcp", "127.0.0.1", 15020, 1, 0.1, false};
  EXPECT_THROW(validate_endpoint(settings, map), std::exception);
  settings.allow_physical_reads = true; EXPECT_NO_THROW(validate_endpoint(settings, map));
}
TEST(IndustrialMap, TransportRejectsInvalidSettingsAndNonReadOperationsBeforeIO)
{
  TcpSettings settings{"mock_tcp", "127.0.0.1", 15020, 1, 0.1, false};
  ReadOnlyTcp transport(settings);
  EXPECT_THROW(transport.read({16, 0, 1, {}}), std::exception);
  EXPECT_THROW(transport.read({3, 0, 126, {}}), std::exception);
  EXPECT_THROW(transport.read({3, std::numeric_limits<int>::max(), 1, {}}), std::exception);
  EXPECT_THROW(transport.read({3, 0, 1, {}}), std::exception);  // Not connected.
  settings.timeout = std::numeric_limits<double>::quiet_NaN();
  EXPECT_THROW(ReadOnlyTcp{settings}, std::exception);
}
