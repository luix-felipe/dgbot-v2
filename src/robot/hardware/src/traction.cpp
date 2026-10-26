#include "dgbot_hardware/traction.hpp"

#include <algorithm>
#include <cmath>
#include <cstring>
#include <limits>
#include <set>
#include <stdexcept>
#include <yaml-cpp/yaml.h>

namespace dgbot_hardware::traction
{
namespace
{
void require(bool condition, const std::string & reason)
{if (!condition) {throw std::runtime_error(reason);}}
void keys(const YAML::Node & node, const std::set<std::string> & expected)
{
  require(node.IsMap(), "Expected traction policy mapping");
  std::set<std::string> found;
  for (const auto & entry : node) {
    require(found.insert(entry.first.as<std::string>()).second, "Duplicate policy key");
  }
  require(found == expected, "Missing or unknown traction policy key");
}
bool zero(const Wheels & wheels)
{return std::all_of(wheels.begin(), wheels.end(), [](double v) {return v == 0.0;});}
template<class Words>
void put(Words & words, std::size_t offset, std::uint32_t value)
{words[offset] = static_cast<std::uint16_t>(value >> 16); words[offset + 1] = value & 0xffff;}
template<class Words>
std::uint32_t get(const Words & words, std::size_t offset)
{return (static_cast<std::uint32_t>(words[offset]) << 16) | words[offset + 1];}
std::uint32_t bits(std::int32_t value)
{std::uint32_t result; std::memcpy(&result, &value, sizeof(result)); return result;}
std::int32_t signed_bits(std::uint32_t value)
{std::int32_t result; std::memcpy(&result, &value, sizeof(result)); return result;}
double age(Time now, Time then) {return std::chrono::duration<double>(now - then).count();}
}  // namespace

Policy load_policy(const std::string & path)
{
  const auto root = YAML::LoadFile(path);
  keys(root, {"schema_version", "mode", "map_id", "host", "port", "unit_id", "io_timeout",
    "cycle", "command_timeout", "feedback_timeout", "ack_timeout", "axes"});
  require(root["schema_version"].as<int>() == 1, "Unsupported traction schema");
  Policy p;
  p.mode = root["mode"].as<std::string>(); p.map_id = root["map_id"].as<std::string>();
  p.host = root["host"].as<std::string>(); p.port = root["port"].as<int>();
  p.unit_id = root["unit_id"].as<int>(); p.io_timeout = root["io_timeout"].as<double>();
  p.cycle = root["cycle"].as<double>(); p.command_timeout = root["command_timeout"].as<double>();
  p.feedback_timeout = root["feedback_timeout"].as<double>();
  p.ack_timeout = root["ack_timeout"].as<double>();
  keys(root["axes"], std::set<std::string>(joints.begin(), joints.end()));
  for (std::size_t i = 0; i < 4; ++i) {
    const auto a = root["axes"][joints[i]];
    keys(a, {"command_scale", "position_scale", "velocity_scale", "command_sign",
      "encoder_sign", "max_velocity"});
    p.axes[i] = {a["command_scale"].as<double>(), a["position_scale"].as<double>(),
      a["velocity_scale"].as<double>(), a["max_velocity"].as<double>(),
      a["command_sign"].as<int>(), a["encoder_sign"].as<int>()};
  }
  validate(p); return p;
}
void validate(const Policy & p)
{
  require(p.mode == "synthetic_tcp" && p.map_id == "dgbot-traction-synthetic-v1" &&
    p.host == "127.0.0.1" && p.port >= 1024 && p.port <= 65535 && p.unit_id == 1,
    "Traction writes are restricted to the synthetic loopback fixture; physical G0 not released");
  for (double value : {p.io_timeout, p.cycle, p.command_timeout, p.feedback_timeout, p.ack_timeout}) {
    require(std::isfinite(value) && value >= 0.001 && value <= 2.0, "Invalid traction timing");
  }
  require(p.cycle < p.command_timeout && p.cycle < p.feedback_timeout &&
    p.io_timeout < p.ack_timeout && p.cycle < p.ack_timeout, "Inconsistent traction timing");
  for (const auto & axis : p.axes) {
    for (double value : {axis.command_scale, axis.position_scale, axis.velocity_scale, axis.max_velocity}) {
      require(std::isfinite(value) && value > 0, "Invalid traction scale/limit");
    }
    require((axis.command_sign == 1 || axis.command_sign == -1) &&
      (axis.encoder_sign == 1 || axis.encoder_sign == -1), "Invalid traction sign");
    require(axis.max_velocity / axis.command_scale < std::numeric_limits<std::int32_t>::max(),
      "Command scale exceeds wire range");
  }
}
const char * name(State state)
{
  switch (state) {
    case State::observing: return "observing";
    case State::ready: return "ready";
    case State::arming: return "arming";
    case State::armed: return "armed";
    case State::disarming: return "disarming";
    default: return "fault";
  }
}
CommandWords encode_command(const Policy & p, const Command & c)
{
  validate(p);
  require(c.session != 0 && c.sequence != 0 && c.boot != 0, "Invalid command identity");
  require(c.op == Op::inhibit || c.op == Op::enable || c.op == Op::velocity, "Invalid opcode");
  require(c.op == Op::velocity || zero(c.velocity), "Enable/inhibit must carry zero");
  CommandWords words{}; words[0] = magic; words[1] = protocol;
  put(words, 2, c.session); put(words, 4, c.sequence);
  words[6] = static_cast<std::uint16_t>(c.op); put(words, 7, c.boot);
  for (std::size_t i = 0; i < 4; ++i) {
    const auto & a = p.axes[i];
    require(std::isfinite(c.velocity[i]) && std::abs(c.velocity[i]) <= a.max_velocity,
      "Whole command rejected: invalid or out-of-envelope wheel");
    const auto raw = static_cast<std::int32_t>(std::llround(c.velocity[i] / a.command_scale * a.command_sign));
    require(std::abs(static_cast<double>(raw) * a.command_scale) <= a.max_velocity,
      "Quantized command exceeds whole-vector envelope");
    put(words, 9 + 2 * i, bits(raw));
  }
  return words;
}
Command decode_command(const Policy & p, const CommandWords & words)
{
  require(words[0] == magic && words[1] == protocol, "Command protocol mismatch");
  Command c; c.session = get(words, 2); c.sequence = get(words, 4);
  c.op = static_cast<Op>(words[6]); c.boot = get(words, 7);
  for (std::size_t i = 0; i < 4; ++i) {
    c.velocity[i] = signed_bits(get(words, 9 + i * 2)) * p.axes[i].command_scale * p.axes[i].command_sign;
  }
  (void)encode_command(p, c); return c;
}
FeedbackWords encode_feedback(const Feedback & f)
{
  FeedbackWords w{}; w[0] = magic; w[1] = protocol; w[2] = f.program_version;
  put(w, 3, f.boot); put(w, 5, f.session); put(w, 7, f.ack); put(w, 9, f.sample);
  w[11] = f.running | (f.permissive << 1) | (f.estop << 2) | (f.enabled << 3);
  for (std::size_t i = 0; i < 4; ++i) {
    w[12 + i] = f.ready[i] | (f.fault[i] << 1) | (f.active[i] << 2);
    put(w, 16 + 2 * i, bits(f.position[i])); put(w, 24 + 2 * i, bits(f.velocity[i]));
  }
  put(w, 32, f.sample); return w;
}
Feedback decode_feedback(const FeedbackWords & w)
{
  require(w[0] == magic && w[1] == protocol && get(w, 9) == get(w, 32),
    "Feedback protocol/coherence mismatch");
  require((w[11] & ~15u) == 0, "Unknown PLC flags");
  Feedback f; f.program_version = w[2]; f.boot = get(w, 3); f.session = get(w, 5);
  f.ack = get(w, 7); f.sample = get(w, 9);
  f.running = w[11] & 1; f.permissive = w[11] & 2; f.estop = w[11] & 4; f.enabled = w[11] & 8;
  for (std::size_t i = 0; i < 4; ++i) {
    require((w[12 + i] & ~7u) == 0, "Unknown drive flags");
    f.ready[i] = w[12 + i] & 1; f.fault[i] = w[12 + i] & 2; f.active[i] = w[12 + i] & 4;
    f.position[i] = signed_bits(get(w, 16 + 2 * i)); f.velocity[i] = signed_bits(get(w, 24 + 2 * i));
  }
  return f;
}
std::int64_t encoder_delta(std::int32_t previous, std::int32_t current)
{
  auto delta = static_cast<std::int64_t>(current) - previous;
  if (delta > INT32_MAX) {delta -= (INT64_C(1) << 32);}
  if (delta < INT32_MIN) {delta += (INT64_C(1) << 32);}
  return delta;
}

Session::Session(const Policy & p, std::uint32_t session) : policy_(p), session_(session)
{validate(p); require(session != 0, "Zero session is forbidden");}
void Session::fail(const std::string & reason)
{
  if (state_ != State::fault) {state_ = State::fault; reason_ = reason; pending_.reset();}
}
void Session::observe(const Feedback & f, Time now)
{
  if (state_ == State::fault) {return;}
  if (f.program_version != program || !f.boot || !f.sample || !f.running || !f.permissive || f.estop) {
    fail("PLC identity/permissive/E-stop invalid"); return;
  }
  for (std::size_t i = 0; i < 4; ++i) {
    if (!f.ready[i] || f.fault[i] || f.active[i] != f.enabled) {
      fail("Drive not ready, faulted or inconsistent: whole base inhibited"); return;
    }
  }
  if (samples_ && f.boot != boot_) {fail("PLC reboot invalidated session"); return;}
  if (samples_ && f.sample < sample_) {fail("Acquisition counter regressed/wrapped"); return;}
  if (samples_ && age(now, acquired_) > policy_.feedback_timeout) {
    fail("Feedback acquisition deadline missed"); return;
  }
  if (!samples_ || f.sample != sample_) {
    for (std::size_t i = 0; i < 4; ++i) {
      const auto & a = policy_.axes[i];
      const double velocity = static_cast<double>(f.velocity[i]) * a.velocity_scale * a.encoder_sign;
      const auto delta = samples_ ? encoder_delta(counts_[i], f.position[i]) : 0;
      const double displacement = static_cast<double>(delta) * a.position_scale * a.encoder_sign;
      const double position = samples_ ? position_[i] + displacement :
        static_cast<double>(f.position[i]) * a.position_scale * a.encoder_sign;
      if (!std::isfinite(velocity) || !std::isfinite(displacement) || !std::isfinite(position) ||
        std::abs(velocity) > a.max_velocity || (samples_ &&
        std::abs(displacement) > a.max_velocity * age(now, acquired_) + 2 * a.position_scale))
      {fail("Encoder velocity/discontinuity outside approved test envelope"); return;}
      position_[i] = position;
      velocity_[i] = velocity; counts_[i] = f.position[i];
    }
    acquired_ = now; boot_ = f.boot; sample_ = f.sample;
    samples_ = std::min(samples_ + 1, 2u);
  }
  if ((state_ == State::observing || state_ == State::ready) && f.enabled) {
    fail("Unexpected enabled outputs before explicit arm"); return;
  }
  if (state_ == State::observing && samples_ >= 2) {
    state_ = State::ready; reason_ = "disarmed; explicit arm required";
  }
  if (pending_ && sent_) {
    if (f.session != 0 && f.session != session_) {fail("Foreign session"); return;}
    if (f.session == session_ && f.ack > pending_->sequence) {fail("Unexpected future ACK"); return;}
    if (f.session == session_ && f.ack == pending_->sequence) {
      const bool expected_enabled = pending_->op != Op::inhibit;
      if (f.enabled != expected_enabled) {fail("ACK and drive enable disagree"); return;}
      ack_ = f.ack;
      if (state_ == State::arming) {state_ = State::armed; reason_ = "enable acknowledged";}
      if (state_ == State::disarming) {state_ = State::ready; reason_ = "inhibit acknowledged";}
      pending_.reset();
    }
  }
  if (state_ == State::armed && (!f.enabled || f.session != session_)) {
    fail("Drive enable/session lost");
  }
}
void Session::offer(const Wheels & wheels, std::uint64_t generation, Time produced, Time now)
{
  if (state_ == State::fault) {return;}
  if (generation <= generation_ || produced > now || age(now, produced) > policy_.command_timeout) {
    fail("Invalid/stale command generation"); return;
  }
  for (std::size_t i = 0; i < 4; ++i) {
    if (!std::isfinite(wheels[i]) || std::abs(wheels[i]) > policy_.axes[i].max_velocity) {
      fail("Whole vector rejected; no per-wheel clipping"); return;
    }
  }
  if ((state_ == State::observing || state_ == State::ready || state_ == State::arming) && !zero(wheels)) {
    fail("Nonzero command before confirmed enable"); return;
  }
  latest_ = wheels; generation_ = generation; produced_ = produced; offered_ = true;
}
void Session::queue(Op op, const Wheels & wheels, Time now)
{
  if (sequence_ == UINT32_MAX) {fail("Sequence exhausted; new session required"); return;}
  pending_ = Command{session_, ++sequence_, boot_, op, wheels};
  sent_ = false; pending_since_ = now;
}
bool Session::request_enable(bool enabled, Time now)
{
  tick(now);
  if (state_ == State::fault || !valid()) {return false;}
  if (enabled) {
    if (state_ != State::ready || !offered_ || !zero(latest_) ||
      age(now, produced_) > policy_.command_timeout) {return false;}
    state_ = State::arming; queue(Op::enable, {}, now);
  } else {
    if (state_ == State::ready) {return true;}
    state_ = State::disarming; latest_ = {}; queue(Op::inhibit, {}, now);
  }
  return true;
}
void Session::tick(Time now)
{
  if (state_ == State::fault) {return;}
  if (samples_ && age(now, acquired_) > policy_.feedback_timeout) {
    fail("Feedback acquisition frozen/stale"); return;
  }
  if ((state_ == State::armed || state_ == State::arming) &&
    (!offered_ || age(now, produced_) > policy_.command_timeout))
  {fail("Controller command generation expired"); return;}
  if (pending_ && age(now, pending_since_) > policy_.ack_timeout) {
    fail("Application ACK deadline expired; execution unknown"); return;
  }
  if (state_ == State::armed && !pending_ && generation_ != sent_generation_) {
    sent_generation_ = generation_; queue(Op::velocity, latest_, now);
  }
}
std::optional<Command> Session::take_command(Time now)
{
  tick(now);
  if (!pending_ || sent_ || state_ == State::fault) {return std::nullopt;}
  sent_ = true; return pending_;
}
Command Session::emergency_inhibit()
{
  // One best-effort inhibit is not a physical stop confirmation and never clears fault.
  return {session_, sequence_ == UINT32_MAX ? sequence_ : ++sequence_, boot_, Op::inhibit, {}};
}
}  // namespace dgbot_hardware::traction
