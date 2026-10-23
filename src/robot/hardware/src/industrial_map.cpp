#include "dgbot_hardware/industrial.hpp"

#include <algorithm>
#include <arpa/inet.h>
#include <cmath>
#include <cstring>
#include <map>
#include <set>
#include <stdexcept>

namespace dgbot_hardware::industrial
{
namespace
{
void keys(const YAML::Node & node, const std::set<std::string> & required,
  const std::set<std::string> & optional = {})
{
  if (!node.IsMap()) {throw std::runtime_error("Expected YAML mapping");}
  std::set<std::string> seen;
  for (const auto & item : node) {
    const auto key = item.first.as<std::string>();
    if (!seen.insert(key).second || (!required.count(key) && !optional.count(key))) {
      throw std::runtime_error("Duplicate or unsupported map key: " + key);
    }
  }
  for (const auto & key : required) {
    if (!node[key]) {throw std::runtime_error("Missing map key: " + key);}
  }
}
std::string text(const YAML::Node & node, const char * key)
{
  auto value = node[key].as<std::string>();
  if (value.empty()) {throw std::runtime_error(std::string("Empty map key: ") + key);}
  return value;
}
}  // namespace

RegisterMap parse_map(const YAML::Node & root)
{
  keys(root, {"schema_version", "map_id", "revision", "kind", "read_only",
    "byte_order", "word_order", "evidence", "fields"});
  if (root["schema_version"].as<int>() != 1 || !root["read_only"].as<bool>()) {
    throw std::runtime_error("Only schema 1, read_only=true maps are supported");
  }
  RegisterMap map;
  map.id = text(root, "map_id"); map.revision = text(root, "revision");
  map.kind = text(root, "kind");
  if ((text(root, "byte_order") != "big_endian" && text(root, "byte_order") != "little_endian") ||
    (text(root, "word_order") != "msw_first" && text(root, "word_order") != "lsw_first"))
  {throw std::runtime_error("Invalid map byte/word layout");}
  if (map.kind != "synthetic" && map.kind != "physical") {throw std::runtime_error("Unknown map kind");}
  const auto evidence = root["evidence"];
  keys(evidence, {"source", "program_version", "reviewed_by", "approved"});
  map.source = text(evidence, "source"); map.program_version = text(evidence, "program_version");
  map.reviewed_by = text(evidence, "reviewed_by"); map.approved = evidence["approved"].as<bool>();
  if (map.kind == "physical" && !map.approved) {throw std::runtime_error("Physical map is not approved");}
  if (map.kind == "synthetic" && map.approved) {throw std::runtime_error("Synthetic map cannot be approved as physical");}
  const std::set<std::string> components = {"plc", "front_left", "front_right", "rear_left", "rear_right"};
  const std::set<std::string> roles = {"heartbeat", "running", "ready", "fault", "telemetry"};
  const auto fields = root["fields"];
  if (!fields.IsSequence() || fields.size() == 0 || fields.size() > 128) {
    throw std::runtime_error("Map requires 1..128 fields");
  }
  std::set<std::string> names;
  std::map<std::string, int> role_counts;
  for (const auto & node : fields) {
    keys(node, {"name", "component", "role", "function", "address", "type", "unit",
      "scale", "offset", "min", "max", "access", "read_side_effects"},
      {"bit", "byte_order", "word_order"});
    Field field;
    field.name = text(node, "name"); field.component = text(node, "component");
    field.role = text(node, "role"); field.type = text(node, "type"); field.unit = text(node, "unit");
    field.function = node["function"].as<int>(); field.address = node["address"].as<int>();
    field.scale = node["scale"].as<double>(); field.offset = node["offset"].as<double>();
    field.minimum = node["min"].as<double>(); field.maximum = node["max"].as<double>();
    field.byte_order = node["byte_order"] ? text(node, "byte_order") : text(root, "byte_order");
    field.word_order = node["word_order"] ? text(node, "word_order") : text(root, "word_order");
    field.bit = node["bit"] ? node["bit"].as<int>() : -1;
    if (!names.insert(field.name).second || !components.count(field.component) || !roles.count(field.role)) {
      throw std::runtime_error("Invalid or duplicate field/component/role: " + field.name);
    }
    if (field.type == "u16" || field.type == "i16") {field.words = 1;}
    else if (field.type == "u32" || field.type == "i32" || field.type == "f32") {field.words = 2;}
    else {throw std::runtime_error("Unsupported field type: " + field.type);}
    if ((field.function != 3 && field.function != 4) || field.address < 0 ||
      field.address > 65536 - field.words || text(node, "access") != "read" ||
      text(node, "read_side_effects") != "none")
    {throw std::runtime_error("Unapproved read function/address/access/side effect");}
    if ((field.byte_order != "big_endian" && field.byte_order != "little_endian") ||
      (field.word_order != "msw_first" && field.word_order != "lsw_first") ||
      field.bit < -1 || field.bit > 15 || (field.bit >= 0 && field.type != "u16"))
    {throw std::runtime_error("Invalid byte/word/bit layout");}
    if (!std::isfinite(field.scale) || field.scale == 0 || !std::isfinite(field.offset) ||
      !std::isfinite(field.minimum) || !std::isfinite(field.maximum) || field.minimum > field.maximum)
    {throw std::runtime_error("Invalid scale, offset or range");}
    if (field.role != "telemetry") {
      if (field.scale != 1 || field.offset != 0 ||
        (field.type != "u16" && field.type != "u32"))
      {throw std::runtime_error("Status roles require unscaled unsigned words");}
      if ((field.role == "running" || field.role == "ready") &&
        (field.minimum != 0 || field.maximum != 1))
      {throw std::runtime_error("Boolean role requires range 0..1");}
      if ((field.role == "heartbeat" && field.bit >= 0) ||
        ((field.role == "heartbeat" || field.role == "fault") && field.minimum < 0))
      {throw std::runtime_error("Heartbeat requires a counter; fault requires an unsigned code/bit");}
      if (field.role == "fault" && field.bit >= 0 && (field.minimum != 0 || field.maximum != 1)) {
        throw std::runtime_error("Fault bit requires range 0..1");
      }
      if ((field.component == "plc" && field.role != "heartbeat" && field.role != "running") ||
        (field.component != "plc" && field.role != "ready" && field.role != "fault"))
      {throw std::runtime_error("Status role belongs to the wrong component");}
      ++role_counts[field.component + "/" + field.role];
    }
    map.fields.push_back(field);
  }
  for (const auto & component : components) {
    const std::vector<std::string> required = component == "plc" ?
      std::vector<std::string>{"heartbeat", "running"} : std::vector<std::string>{"ready", "fault"};
    for (const auto & role : required) {
      if (role_counts[component + "/" + role] != 1) {
        throw std::runtime_error("Exactly one status field required: " + component + "/" + role);
      }
    }
  }
  std::vector<std::size_t> order;
  for (std::size_t i = 0; i < map.fields.size(); ++i) {order.push_back(i);}
  std::sort(order.begin(), order.end(), [&map](auto a, auto b) {
    const auto & x = map.fields[a]; const auto & y = map.fields[b];
    return x.function != y.function ? x.function < y.function : x.address < y.address;
  });
  for (const auto index : order) {
    const auto & field = map.fields[index];
    if (!map.blocks.empty()) {
      auto & block = map.blocks.back();
      const int end = std::max(block.address + block.words, field.address + field.words);
      // Merge only overlapping/adjacent approved registers, never unknown gaps.
      if (block.function == field.function && field.address <= block.address + block.words &&
        end - block.address <= 125)
      {block.words = end - block.address; block.fields.push_back(index); continue;}
    }
    map.blocks.push_back({field.function, field.address, field.words, {index}});
  }
  if (map.blocks.size() > 32) {throw std::runtime_error("Map exceeds 32 bounded read blocks");}
  return map;
}

RegisterMap load_map(const std::string & filename) {return parse_map(YAML::LoadFile(filename));}

void validate_endpoint(const TcpSettings & settings, const RegisterMap & map)
{
  in_addr address{};
  if (inet_pton(AF_INET, settings.host.c_str(), &address) != 1 || settings.port < 1 ||
    settings.port > 65535 || settings.unit_id < 0 || settings.unit_id > 255 ||
    !std::isfinite(settings.timeout) || settings.timeout < 0.01 || settings.timeout > 2.0)
  {throw std::runtime_error("Explicit numeric IPv4/port/unit and bounded timeout required");}
  if (settings.mode == "mock_tcp") {
    if (settings.host != "127.0.0.1" || settings.port < 1024 || map.kind != "synthetic" || settings.allow_physical_reads) {
      throw std::runtime_error("Mock transport requires loopback and synthetic map, without physical authorization");
    }
  } else if (settings.mode == "physical_tcp") {
    if (map.kind != "physical" || !map.approved || !settings.allow_physical_reads) {
      throw std::runtime_error("Physical reads require explicit authorization and an approved physical map");
    }
  } else {throw std::runtime_error("Unknown transport mode; no fallback");}
}

double decode(const Field & field, const std::vector<std::uint16_t> & input)
{
  if (input.size() != static_cast<std::size_t>(field.words)) {throw std::runtime_error("Wrong word count");}
  auto words = input;
  if (field.byte_order == "little_endian") {
    for (auto & word : words) {word = static_cast<std::uint16_t>((word >> 8) | (word << 8));}
  }
  if (field.word_order == "lsw_first") {std::reverse(words.begin(), words.end());}
  const std::uint32_t bits = words.size() == 1 ? words[0] :
    (static_cast<std::uint32_t>(words[0]) << 16) | words[1];
  double value = bits;
  if (field.bit >= 0) {value = (bits >> field.bit) & 1u;}
  else if (field.type == "i16") {value = bits & 0x8000u ? static_cast<double>(bits) - 65536.0 : bits;}
  else if (field.type == "i32") {value = bits & 0x80000000u ? static_cast<double>(bits) - 4294967296.0 : bits;}
  else if (field.type == "f32") {
    static_assert(sizeof(float) == sizeof(bits));
    float result; std::memcpy(&result, &bits, sizeof(result)); value = result;
  }
  value = value * field.scale + field.offset;
  if (!std::isfinite(value) || value < field.minimum || value > field.maximum) {
    throw std::runtime_error("Non-finite or out-of-range value: " + field.name);
  }
  return value;
}
}  // namespace dgbot_hardware::industrial
