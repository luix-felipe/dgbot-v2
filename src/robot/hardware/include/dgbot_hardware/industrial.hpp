#pragma once

#include <cstdint>
#include <memory>
#include <string>
#include <vector>

#include <yaml-cpp/yaml.h>

namespace dgbot_hardware::industrial
{
struct Field
{
  std::string name, component, role, type, unit, byte_order, word_order;
  // address is zero-based Modbus PDU addressing, not a 4xxxx reference label.
  int function{3}, address{0}, words{1}, bit{-1};
  double scale{1}, offset{0}, minimum{0}, maximum{0};
};
struct Block
{
  int function, address, words;
  std::vector<std::size_t> fields;
};
struct RegisterMap
{
  // program_version is reviewed map metadata, not a version read from the PLC.
  std::string id, revision, kind, source, program_version, reviewed_by;
  bool approved{false};
  std::vector<Field> fields;
  std::vector<Block> blocks;
};
struct TcpSettings
{
  std::string mode, host;
  int port{0}, unit_id{1};
  double timeout{0.1};
  bool allow_physical_reads{false};
};

RegisterMap parse_map(const YAML::Node & root);
RegisterMap load_map(const std::string & filename);
void validate_endpoint(const TcpSettings & settings, const RegisterMap & map);
double decode(const Field & field, const std::vector<std::uint16_t> & words);

// The public transport deliberately has no write or raw-request operation.
// FC03/FC04 observation only; do not reuse this API for traction commands.
class ReadOnlyTcp
{
public:
  explicit ReadOnlyTcp(const TcpSettings & settings);
  ~ReadOnlyTcp();
  ReadOnlyTcp(const ReadOnlyTcp &) = delete;
  ReadOnlyTcp & operator=(const ReadOnlyTcp &) = delete;
  void connect();
  void close();
  std::vector<std::uint16_t> read(const Block & block);
private:
  struct Impl;
  std::unique_ptr<Impl> impl_;
};
}  // namespace dgbot_hardware::industrial
