#pragma once

#include <array>
#include <chrono>
#include <cstdint>
#include <memory>
#include <optional>
#include <string>

namespace dgbot_hardware::traction
{
// Monotonic local deadlines: ROS/simulation time must not extend a TCP lease.
using Clock = std::chrono::steady_clock;
using Time = Clock::time_point;
using Wheels = std::array<double, 4>;
inline constexpr std::array<const char *, 4> joints{{
  "front_left_wheel_joint", "front_right_wheel_joint",
  "rear_left_wheel_joint", "rear_right_wheel_joint"}};
// These addresses and representations are ONLY a test protocol, not a Delta map.
inline constexpr int command_address = 1000, feedback_address = 2000;
inline constexpr std::size_t command_words = 17, feedback_words = 34;
inline constexpr std::uint16_t magic = 0xd613, protocol = 1, program = 0x1301;
using CommandWords = std::array<std::uint16_t, command_words>;
using FeedbackWords = std::array<std::uint16_t, feedback_words>;

struct Axis
{
  // Command/velocity scales are rad/s per wire unit; position is rad/count.
  // Command and encoder signs are independent, not evidence of physical wiring.
  double command_scale{}, position_scale{}, velocity_scale{}, max_velocity{};
  int command_sign{}, encoder_sign{};
};
struct Policy
{
  std::string mode, host, map_id;
  int port{}, unit_id{};
  double io_timeout{}, cycle{}, command_timeout{}, feedback_timeout{}, ack_timeout{};
  std::array<Axis, 4> axes{};
};
Policy load_policy(const std::string & path);
void validate(const Policy & policy);

enum class Op : std::uint16_t {inhibit = 0, enable = 1, velocity = 2};
enum class State {observing, ready, arming, armed, disarming, fault};
const char * name(State state);
struct Command
{
  std::uint32_t session{}, sequence{}, boot{};
  Op op{Op::inhibit};
  Wheels velocity{};
};
struct Feedback
{
  std::uint16_t program_version{program};
  // sample advances on coherent acquisition of all four encoders, not merely
  // a PLC scan/heartbeat or another successful read of the same register block.
  std::uint32_t boot{}, session{}, ack{}, sample{};
  bool running{}, permissive{}, estop{}, enabled{};
  std::array<bool, 4> ready{}, fault{}, active{};
  std::array<std::int32_t, 4> position{}, velocity{};
};
CommandWords encode_command(const Policy &, const Command &);
Command decode_command(const Policy &, const CommandWords &);
FeedbackWords encode_feedback(const Feedback &);
Feedback decode_feedback(const FeedbackWords &);
std::int64_t encoder_delta(std::int32_t previous, std::int32_t current);

// Single-owner state machine. No networking, ROS clock, auto-enable or auto-reset.
class Session
{
public:
  Session(const Policy &, std::uint32_t session);
  void observe(const Feedback &, Time);
  void offer(const Wheels &, std::uint64_t generation, Time produced, Time now);
  bool request_enable(bool enabled, Time now);
  void tick(Time);
  std::optional<Command> take_command(Time);
  Command emergency_inhibit();
  void fail(const std::string &);
  State state() const {return state_;}
  const std::string & reason() const {return reason_;}
  const Wheels & position() const {return position_;}
  const Wheels & velocity() const {return velocity_;}
  bool valid() const {return samples_ >= 2 && state_ != State::fault;}
  Time acquired() const {return acquired_;}
  std::uint32_t ack() const {return ack_;}
  std::uint32_t id() const {return session_;}
private:
  void queue(Op, const Wheels &, Time);
  Policy policy_;
  State state_{State::observing};
  std::string reason_{"waiting for two advancing feedback samples"};
  std::uint32_t session_{}, boot_{}, sequence_{}, sample_{}, ack_{};
  unsigned samples_{};
  Time acquired_{}, produced_{}, pending_since_{};
  std::uint64_t generation_{}, sent_generation_{};
  Wheels latest_{}, position_{}, velocity_{};
  std::array<std::int32_t, 4> counts_{};
  bool offered_{}, sent_{};
  std::optional<Command> pending_;
};

// Deliberately separate from Sprint 12's ReadOnlyTcp. Only fixed synthetic FC03/16.
class TractionTcp
{
public:
  explicit TractionTcp(const Policy &);
  ~TractionTcp();
  TractionTcp(const TractionTcp &) = delete;
  TractionTcp & operator=(const TractionTcp &) = delete;
  void connect();
  void close();
  Feedback read();
  void write(const Command &);
private:
  struct Impl;
  std::unique_ptr<Impl> impl_;
};

struct Snapshot
{
  Wheels position{}, velocity{};
  // Local time when acquisition advanced; copying/publishing must not refresh it.
  Time acquired{};
  State state{State::observing};
  std::uint32_t session{}, ack{};
  bool valid{};
};
class Worker
{
public:
  explicit Worker(const Policy &);
  ~Worker();
  Worker(const Worker &) = delete;
  Worker & operator=(const Worker &) = delete;
  bool start();
  void stop();
  // Nonblocking bounded buffer operations; false means no exchange, not new data.
  bool offer(const Wheels &, Time);
  bool snapshot(Snapshot &) const;
  // Non-RT: transitions require matching application ACK and feedback state.
  // Disable while already ready may succeed from fresh disabled feedback alone.
  // Neither result confirms a physical stop; this transport is synthetic only.
  bool set_enabled(bool);
  void inhibit();
  std::string reason() const;
private:
  struct Impl;
  std::unique_ptr<Impl> impl_;
};
}  // namespace dgbot_hardware::traction
