#pragma once

#include <charconv>
#include <map>
#include <stdexcept>
#include <string>

#include "diagnostic_msgs/msg/diagnostic_array.hpp"
#include "diagnostic_msgs/msg/key_value.hpp"
#include "rclcpp/rclcpp.hpp"

namespace dgbot_navigation::offline
{
inline constexpr char identity[] = "synthetic-autonomy-v1";
inline constexpr char map_id[] = "synthetic-map-v1";
inline constexpr char session_id[] = "synthetic-aba-v1";
template<class T> T parameter(rclcpp::Node & node, const std::string & name, const T & initial)
{
  rcl_interfaces::msg::ParameterDescriptor descriptor; descriptor.read_only = true;
  return node.declare_parameter<T>(name, initial, descriptor);
}
inline void require_fixture(rclcpp::Node & node)
{
  if (parameter<std::string>(node, "source_mode", "") != "fixture" ||
    parameter<std::string>(node, "profile_id", "") != identity ||
    node.get_parameter("use_sim_time").as_bool() || std::string(node.get_namespace()) != "/autonomy/offline")
  {throw std::invalid_argument("Only explicit /autonomy/offline fixture with system time is implemented; physical/replay blocked");}
}
inline double steady()
{return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count();}
inline std::int64_t stamp_ns(const builtin_interfaces::msg::Time & stamp)
{
  return stamp.sec >= 0 && stamp.nanosec < 1000000000U ?
         static_cast<std::int64_t>(stamp.sec)*1000000000LL+stamp.nanosec : 0;
}
inline std::string owner(const rclcpp::MessageInfo & info)
{
  const auto & gid = info.get_rmw_message_info().publisher_gid;
  return {reinterpret_cast<const char *>(gid.data), sizeof(gid.data)};
}
inline std::uint64_t decimal(const std::string & text)
{
  std::uint64_t value = 0;
  const auto parsed = std::from_chars(text.data(), text.data()+text.size(), value);
  if (text.empty() || parsed.ec != std::errc() || parsed.ptr != text.data()+text.size() || !value) {
    throw std::invalid_argument("Expected positive decimal counter/stamp");
  }
  return value;
}
inline std::map<std::string, std::string> fields(const diagnostic_msgs::msg::DiagnosticStatus & status)
{
  if (status.values.size() > 8 || status.hardware_id != identity) {throw std::invalid_argument("Wrong fixture provenance");}
  std::map<std::string, std::string> result;
  for (const auto & item : status.values) {
    if (item.key.size() > 64 || item.value.size() > 128 || !result.emplace(item.key, item.value).second) {
      throw std::invalid_argument("Duplicate/unbounded diagnostic field");
    }
  }
  return result;
}
inline void field(diagnostic_msgs::msg::DiagnosticStatus & status, const std::string & key, const std::string & value)
{
  diagnostic_msgs::msg::KeyValue item; item.key = key; item.value = value;
  status.values.push_back(std::move(item));
}
}  // namespace dgbot_navigation::offline
