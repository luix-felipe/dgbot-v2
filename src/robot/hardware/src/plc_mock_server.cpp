// Loopback-only synthetic Modbus TCP fixture. Never use as a PLC emulator on a plant network.
#include "dgbot_hardware/industrial.hpp"

#include <arpa/inet.h>
#include <algorithm>
#include <array>
#include <atomic>
#include <chrono>
#include <cmath>
#include <cstring>
#include <limits>
#include <iostream>
#include <map>
#include <mutex>
#include <poll.h>
#include <set>
#include <sys/socket.h>
#include <thread>
#include <unistd.h>

#include "diagnostic_msgs/msg/diagnostic_array.hpp"
#include "rclcpp/rclcpp.hpp"

namespace dgbot_hardware::industrial
{
class PlcMockServer : public rclcpp::Node
{
public:
  PlcMockServer() : Node("plc_mock_server")
  {
    if (get_parameter("use_sim_time").as_bool()) {throw std::runtime_error("Mock TCP requires wall time");}
    rcl_interfaces::msg::ParameterDescriptor immutable; immutable.read_only = true;
    const auto port = declare_parameter<int>("port", 15020, immutable);
    const auto unit = declare_parameter<std::int64_t>("unit_id", 1, immutable);
    map_ = load_map(declare_parameter<std::string>("map_file", "", immutable));
    if (port < 1024 || port > 65535 || unit < 0 || unit > 255 ||
      map_.kind != "synthetic" || map_.id != "dgbot_synthetic_v1")
    {throw std::runtime_error("Mock requires unprivileged loopback port and the synthetic fixture");}
    unit_ = static_cast<int>(unit);
    const auto fault = declare_parameter<std::string>("fault", "nominal");
    if (!faults_.count(fault)) {throw std::runtime_error("Unknown mock fault");}
    fault_ = fault;
    change_ = add_on_set_parameters_callback([this](const std::vector<rclcpp::Parameter> & parameters) {
        rcl_interfaces::msg::SetParametersResult result; result.successful = true;
        for (const auto & parameter : parameters) {
          if (parameter.get_name() != "fault" || parameter.get_type() != rclcpp::ParameterType::PARAMETER_STRING ||
            !faults_.count(parameter.as_string()))
          {result.successful = false; result.reason = "Only the documented fault selector is mutable"; return result;}
        }
        for (const auto & parameter : parameters) {
          std::lock_guard<std::mutex> lock(mutex_); fault_ = parameter.as_string();
        }
        return result;
      });
    for (auto & count : functions_) {count.store(0);}
    socket_ = ::socket(AF_INET, SOCK_STREAM | SOCK_CLOEXEC, 0);
    if (socket_ < 0) {throw std::runtime_error("Cannot allocate mock socket");}
    int reuse = 1; setsockopt(socket_, SOL_SOCKET, SO_REUSEADDR, &reuse, sizeof(reuse));
    sockaddr_in address{}; address.sin_family = AF_INET;
    address.sin_addr.s_addr = htonl(INADDR_LOOPBACK); address.sin_port = htons(static_cast<std::uint16_t>(port));
    if (bind(socket_, reinterpret_cast<sockaddr *>(&address), sizeof(address)) != 0 || listen(socket_, 4) != 0) {
      ::close(socket_); socket_ = -1; throw std::runtime_error("Cannot bind loopback mock port");
    }
    diagnostics_ = create_publisher<diagnostic_msgs::msg::DiagnosticArray>("hardware/plc_mock/status", 10);
    timer_ = create_wall_timer(std::chrono::milliseconds(100), [this]() {
        diagnostic_msgs::msg::DiagnosticStatus entry;
        entry.name = "dgbot_hardware/plc_mock"; entry.hardware_id = "synthetic-loopback-only";
        entry.message = this->fault();
        auto add = [&entry](const std::string & key, const std::string & value) {
            diagnostic_msgs::msg::KeyValue item; item.key = key; item.value = value; entry.values.push_back(item);
          };
        add("requests", std::to_string(requests_.load()));
        add("write_or_unsupported_requests", std::to_string(blocked_.load()));
        add("connections", std::to_string(connections_.load()));
        for (std::size_t i = 0; i < functions_.size(); ++i) {
          if (functions_[i].load()) {add("fc_" + std::to_string(i), std::to_string(functions_[i].load()));}
        }
        diagnostic_msgs::msg::DiagnosticArray message; message.header.stamp = now();
        message.status.push_back(entry); diagnostics_->publish(message);
      });
    RCLCPP_INFO(get_logger(), "SYNTHETIC_ONLY loopback TCP port=%d; writes rejected", static_cast<int>(port));
    start_ = std::chrono::steady_clock::now();
    worker_ = std::thread([this]() {serve();});
    std::cout << "PLC_MOCK_READY" << std::endl;
  }
  ~PlcMockServer() override
  {
    stop_ = true;
    if (worker_.joinable()) {worker_.join();}
    if (socket_ >= 0) {::close(socket_);}
  }
private:
  std::string fault() {std::lock_guard<std::mutex> lock(mutex_); return fault_;}
  std::map<int, std::uint16_t> registers(int function, const std::string & mode)
  {
    const auto ticks = std::chrono::duration_cast<std::chrono::milliseconds>(
      std::chrono::steady_clock::now() - start_).count() / 100;
    if (mode != previous_fault_) {
      if (mode == "freeze_heartbeat") {frozen_ = static_cast<std::uint16_t>(ticks);}
      previous_fault_ = mode;
    }
    std::map<int, std::uint16_t> result;
    for (const auto & field : map_.fields) {
      if (field.function != function) {continue;}
      double value = 0;
      if (field.role == "heartbeat") {value = mode == "freeze_heartbeat" ? frozen_ : ticks % 65536;}
      else if (field.role == "running") {value = mode == "stopped_plc" ? 0 : 1;}
      else if (field.role == "ready") {value = mode == "drive_not_ready" && field.component == "front_left" ? 0 : 1;}
      else if (field.role == "fault") {value = mode == "fault_drive" && field.component == "front_left" ? 7 : 0;}
      else if (field.type == "i16") {value = -1.25;}
      else if (field.type == "i32") {value = -123456;}
      else if (field.type == "f32") {
        value = mode == "out_of_range" ? 120.0 :
          (mode == "invalid_float" ? std::numeric_limits<double>::quiet_NaN() : 24.5);
      }
      const double raw = (value - field.offset) / field.scale;
      std::uint32_t bits;
      if (field.type == "f32") {const float numeric = static_cast<float>(raw); std::memcpy(&bits, &numeric, sizeof(bits));}
      else {bits = static_cast<std::uint32_t>(static_cast<std::int64_t>(std::llround(raw)));}
      if (field.bit >= 0) {bits <<= field.bit;}
      std::vector<std::uint16_t> words;
      if (field.words == 2) {words.push_back(static_cast<std::uint16_t>(bits >> 16));}
      words.push_back(static_cast<std::uint16_t>(bits));
      if (field.word_order == "lsw_first") {std::reverse(words.begin(), words.end());}
      if (field.byte_order == "little_endian") {
        for (auto & word : words) {word = static_cast<std::uint16_t>((word >> 8) | (word << 8));}
      }
      for (int i = 0; i < field.words; ++i) {result[field.address + i] |= words[i];}
    }
    return result;
  }
  static std::vector<std::uint8_t> response(const std::vector<std::uint8_t> & request,
    const std::vector<std::uint8_t> & pdu)
  {
    const auto size = pdu.size() + 1;
    std::vector<std::uint8_t> reply(request.begin(), request.begin() + 4);
    reply.push_back(static_cast<std::uint8_t>(size >> 8)); reply.push_back(static_cast<std::uint8_t>(size));
    reply.push_back(request[6]); reply.insert(reply.end(), pdu.begin(), pdu.end()); return reply;
  }
  bool send(int client, const std::vector<std::uint8_t> & message)
  {
    std::size_t sent = 0;
    while (sent < message.size() && !stop_) {
      const auto count = ::send(client, message.data() + sent, message.size() - sent, MSG_NOSIGNAL);
      if (count <= 0) {return false;}
      sent += static_cast<std::size_t>(count);
    }
    return sent == message.size();
  }
  bool handle(int client, const std::vector<std::uint8_t> & request)
  {
    const auto function = request[7]; ++requests_; ++functions_[function];
    auto exception = [&](std::uint8_t code) {
        return send(client, response(request, {static_cast<std::uint8_t>(function | 0x80), code}));
      };
    if (function != 3 && function != 4) {++blocked_; return exception(1);}
    if (request.size() != 12 || request[6] != unit_) {return exception(3);}
    const int address = request[8] * 256 + request[9];
    const int count = request[10] * 256 + request[11];
    if (count < 1 || count > 125 || address + count > 65536) {return exception(3);}
    const auto mode = fault();
    if (mode == "disconnect") {return false;}
    if (mode == "timeout") {return true;}  // Deliberately leave this request unanswered.
    if (mode == "exception" || (mode == "missing_drive" && address <= 14 && address + count > 10)) {
      return exception(2);
    }
    const auto bank = registers(function, mode);
    std::vector<std::uint8_t> pdu{function, static_cast<std::uint8_t>(count * 2)};
    for (int i = 0; i < count; ++i) {
      auto found = bank.find(address + i);
      if (found == bank.end()) {return exception(2);}
      pdu.push_back(static_cast<std::uint8_t>(found->second >> 8));
      pdu.push_back(static_cast<std::uint8_t>(found->second));
    }
    auto reply = response(request, pdu);
    if (mode == "wrong_transaction") {reply[1] ^= 1;}
    if (mode == "wrong_byte_count") {reply[8] = 0;}
    if (mode == "truncated") {reply.resize(8); send(client, reply); return false;}
    return send(client, reply);
  }
  void serve()
  {
    while (!stop_) {
      pollfd listening{socket_, POLLIN, 0};
      if (poll(&listening, 1, 50) <= 0) {continue;}
      const int client = accept4(socket_, nullptr, nullptr, SOCK_CLOEXEC);
      if (client < 0) {continue;}
      ++connections_;
      timeval timeout{0, 100000}; setsockopt(client, SOL_SOCKET, SO_SNDTIMEO, &timeout, sizeof(timeout));
      std::vector<std::uint8_t> pending;
      bool open = true;
      while (!stop_ && open) {
        pollfd input{client, POLLIN, 0};
        if (poll(&input, 1, 50) <= 0) {continue;}
        std::array<std::uint8_t, 260> bytes{};
        const auto count = recv(client, bytes.data(), bytes.size(), 0);
        if (count <= 0) {break;}
        pending.insert(pending.end(), bytes.begin(), bytes.begin() + count);
        if (pending.size() > 4096) {break;}
        while (pending.size() >= 8) {
          const auto length = static_cast<std::size_t>(pending[4] * 256 + pending[5]);
          if (pending[2] != 0 || pending[3] != 0 || length < 2 || length > 254) {open = false; break;}
          if (pending.size() < length + 6) {break;}
          const std::vector<std::uint8_t> request(pending.begin(), pending.begin() + length + 6);
          pending.erase(pending.begin(), pending.begin() + length + 6);
          if (!handle(client, request)) {open = false; break;}
        }
      }
      ::close(client);
    }
  }
  const std::set<std::string> faults_ = {"nominal", "disconnect", "timeout", "truncated",
    "exception", "out_of_range", "invalid_float", "freeze_heartbeat", "missing_drive",
    "fault_drive", "drive_not_ready", "stopped_plc", "wrong_transaction", "wrong_byte_count"};
  RegisterMap map_;
  int socket_{-1}, unit_{1};
  std::atomic<bool> stop_{false}; std::thread worker_;
  std::mutex mutex_; std::string fault_, previous_fault_;
  std::uint16_t frozen_{0}; std::chrono::steady_clock::time_point start_;
  std::atomic<std::uint64_t> requests_{0}, blocked_{0}, connections_{0};
  std::array<std::atomic<std::uint64_t>, 256> functions_{};
  rclcpp::Publisher<diagnostic_msgs::msg::DiagnosticArray>::SharedPtr diagnostics_;
  rclcpp::TimerBase::SharedPtr timer_;
  rclcpp::node_interfaces::OnSetParametersCallbackHandle::SharedPtr change_;
};
}  // namespace dgbot_hardware::industrial

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv); int result = 0;
  try {rclcpp::spin(std::make_shared<dgbot_hardware::industrial::PlcMockServer>());}
  catch (const std::exception & error) {RCLCPP_FATAL(rclcpp::get_logger("plc_mock_server"), "%s", error.what()); result = 1;}
  rclcpp::shutdown(); return result;
}
