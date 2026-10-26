#pragma once

// Independent loopback test peer. Never installed as an industrial server/map.
#include "dgbot_hardware/traction.hpp"
#include <arpa/inet.h>
#include <atomic>
#include <cerrno>
#include <cmath>
#include <cstring>
#include <modbus/modbus.h>
#include <mutex>
#include <poll.h>
#include <stdexcept>
#include <sys/socket.h>
#include <thread>
#include <unistd.h>
#include <vector>

namespace traction_test
{
using namespace dgbot_hardware::traction;
inline Policy policy(int port = 15030)
{
  Policy p{"synthetic_tcp", "127.0.0.1", "dgbot-traction-synthetic-v1", port, 1,
    0.03, 0.01, 0.15, 0.20, 0.12, {}};
  for (auto & axis : p.axes) {axis = {0.001, 0.001, 0.001, 2.0, 1, 1};}
  return p;
}
enum class Fault {none, frozen, lost_ack, estop, drive, reboot, version, disconnect,
  ignore_writes, torn, slow};
class Fixture
{
public:
  Fixture()
  {
    listener_ = ::socket(AF_INET, SOCK_STREAM | SOCK_CLOEXEC, 0);
    sockaddr_in address{}; address.sin_family = AF_INET;
    address.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    if (listener_ < 0 || bind(listener_, reinterpret_cast<sockaddr *>(&address), sizeof(address)) ||
      listen(listener_, 1))
    {
      const std::string reason = std::string("Cannot start loopback fixture: ") + std::strerror(errno);
      if (listener_ >= 0) {::close(listener_);}
      throw std::runtime_error(reason);
    }
    socklen_t length = sizeof(address);
    getsockname(listener_, reinterpret_cast<sockaddr *>(&address), &length);
    policy_ = policy(ntohs(address.sin_port));
    feedback_.boot = 17; feedback_.sample = 1;
    feedback_.running = feedback_.permissive = true; feedback_.ready.fill(true);
    thread_ = std::thread([this] {run();});
  }
  ~Fixture()
  {
    quit_ = true;
    if (client_.load() >= 0) {shutdown(client_, SHUT_RDWR);}
    thread_.join(); ::close(listener_);
  }
  const Policy & settings() const {return policy_;}
  void fault(Fault fault) {fault_ = fault;}
  Feedback state() const {std::lock_guard<std::mutex> lock(mutex_); return feedback_;}
  std::vector<Command> writes() const {std::lock_guard<std::mutex> lock(mutex_); return writes_;}
  void measured(const Wheels & velocity)
  {std::lock_guard<std::mutex> lock(mutex_); manual_ = true; measured_ = velocity;}
private:
  void update()
  {
    std::lock_guard<std::mutex> lock(mutex_);
    const auto now = Clock::now();
    const double dt = std::chrono::duration<double>(now - last_scan_).count();
    if (dt < 0.005) {return;}
    last_scan_ = now;
    if (std::chrono::duration<double>(now - lease_).count() > policy_.command_timeout ||
      fault_ == Fault::estop || fault_ == Fault::drive)
    {feedback_.enabled = false; target_ = {};}
    feedback_.active.fill(feedback_.enabled);
    feedback_.estop = fault_ == Fault::estop;
    feedback_.fault[2] = fault_ == Fault::drive;
    feedback_.program_version = fault_ == Fault::version ? 0xffff : program;
    feedback_.boot = fault_ == Fault::reboot ? 18 : 17;
    if (fault_ != Fault::frozen) {
      ++feedback_.sample;
      for (std::size_t i = 0; i < 4; ++i) {
        // Deliberately a test plant, not proof of encoder feedback on hardware.
        const double velocity = manual_ ? measured_[i] : target_[i];
        position_[i] += velocity * dt;
        feedback_.position[i] = static_cast<std::int32_t>(std::llround(position_[i] / policy_.axes[i].position_scale));
        feedback_.velocity[i] = static_cast<std::int32_t>(std::llround(velocity / policy_.axes[i].velocity_scale));
      }
    }
  }
  void apply(const Command & command)
  {
    std::lock_guard<std::mutex> lock(mutex_); writes_.push_back(command);
    if (fault_ == Fault::ignore_writes || command.boot != feedback_.boot ||
      (command.session == feedback_.session && command.sequence <= applied_) ||
      feedback_.estop || feedback_.fault[2]) {return;}
    if (command.op == Op::velocity && (!feedback_.enabled || command.session != feedback_.session)) {return;}
    if (command.session != feedback_.session && feedback_.enabled && command.op != Op::inhibit) {return;}
    feedback_.session = command.session; applied_ = command.sequence;
    feedback_.enabled = command.op != Op::inhibit;
    feedback_.active.fill(feedback_.enabled); target_ = command.velocity;
    if (fault_ != Fault::lost_ack) {feedback_.ack = command.sequence;}
    // Only a new, accepted application command renews this local lease.
    lease_ = Clock::now();
  }
  void run()
  {
    auto * context = modbus_new_tcp("127.0.0.1", policy_.port);
    auto * mapping = modbus_mapping_new(0, 0, feedback_address + feedback_words, 0);
    modbus_set_slave(context, 1); modbus_set_indication_timeout(context, 0, 30000);
    std::uint8_t query[MODBUS_TCP_MAX_ADU_LENGTH];
    while (!quit_) {
      update();
      if (client_.load() < 0) {
        pollfd listener{listener_, POLLIN, 0};
        if (poll(&listener, 1, 5) > 0) {
          client_ = accept4(listener_, nullptr, nullptr, SOCK_CLOEXEC);
          modbus_set_socket(context, client_);
          timeval timeout{0, 30000}; setsockopt(client_, SOL_SOCKET, SO_SNDTIMEO, &timeout, sizeof(timeout));
        }
        continue;
      }
      pollfd peer{client_, POLLIN, 0};
      if (poll(&peer, 1, 5) <= 0) {continue;}
      const int size = modbus_receive(context, query);
      if (size <= 0 || fault_ == Fault::disconnect) {
        ::close(client_); client_ = -1; modbus_set_socket(context, -1); continue;
      }
      const int address = size >= 12 ? query[8] * 256 + query[9] : -1;
      const int count = size >= 12 ? query[10] * 256 + query[11] : -1;
      if (size >= 12 && query[7] == 3 && address == feedback_address && count == static_cast<int>(feedback_words)) {
        auto words = encode_feedback(state());
        if (fault_ == Fault::torn) {++words.back();}
        std::copy(words.begin(), words.end(), mapping->tab_registers + feedback_address);
      } else if (size == static_cast<int>(13 + 2 * command_words) && query[7] == 16 &&
        address == command_address && count == static_cast<int>(command_words))
      {
        CommandWords words{};
        for (std::size_t i = 0; i < words.size(); ++i) {words[i] = query[13 + 2 * i] * 256 + query[14 + 2 * i];}
        try {apply(decode_command(policy_, words));} catch (const std::exception &) {
          modbus_reply_exception(context, query, MODBUS_EXCEPTION_ILLEGAL_DATA_VALUE); continue;
        }
      } else {
        modbus_reply_exception(context, query, MODBUS_EXCEPTION_ILLEGAL_DATA_ADDRESS); continue;
      }
      if (fault_ == Fault::slow) {std::this_thread::sleep_for(std::chrono::milliseconds(90));}
      modbus_reply(context, query, size, mapping);
    }
    if (client_.load() >= 0) {::close(client_); client_ = -1;}
    modbus_mapping_free(mapping); modbus_free(context);
  }
  Policy policy_;
  int listener_{};
  std::atomic<int> client_{-1};
  std::atomic<bool> quit_{false};
  std::atomic<Fault> fault_{Fault::none};
  std::thread thread_;
  mutable std::mutex mutex_;
  Feedback feedback_;
  std::vector<Command> writes_;
  Wheels target_{}, measured_{}, position_{};
  bool manual_{};
  std::uint32_t applied_{};
  Time lease_{Clock::now()}, last_scan_{Clock::now()};
};
template<class Predicate>
bool eventually(Predicate predicate, double seconds = 1.0)
{
  const auto deadline = Clock::now() + std::chrono::duration<double>(seconds);
  do {
    if (predicate()) {return true;}
    std::this_thread::sleep_for(std::chrono::milliseconds(2));
  } while (Clock::now() < deadline);
  return false;
}
}  // namespace traction_test
