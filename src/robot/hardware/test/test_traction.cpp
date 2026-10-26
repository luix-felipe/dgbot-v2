#include "traction_fixture.hpp"
#include <gtest/gtest.h>
#include <fstream>
#include <limits>
#include <yaml-cpp/yaml.h>

using namespace dgbot_hardware::traction;
using traction_test::policy;
namespace
{
Feedback healthy(std::uint32_t sample = 1)
{
  Feedback f; f.boot = 17; f.sample = sample;
  f.running = f.permissive = true; f.ready.fill(true); return f;
}
Time at(double seconds)
{return Time{} + std::chrono::duration_cast<Clock::duration>(std::chrono::duration<double>(seconds));}
struct Armed
{
  Session session{policy(), 42};
  Feedback f{healthy()};
  Armed()
  {
    session.observe(f, at(1)); f.sample = 2; session.observe(f, at(1.01));
    session.offer({}, 1, at(1.01), at(1.01));
    EXPECT_TRUE(session.request_enable(true, at(1.01)));
    const auto command = session.take_command(at(1.01)); EXPECT_TRUE(command.has_value());
    f.session = 42; f.ack = command->sequence; f.enabled = true; f.active.fill(true);
    f.sample = 3; session.observe(f, at(1.02)); EXPECT_EQ(session.state(), State::armed);
  }
};
class PolicyFile
{
public:
  PolicyFile()
  {
    char pattern[] = "/tmp/dgbot-traction-unit-XXXXXX";
    const int fd = mkstemp(pattern);
    if (fd < 0) {throw std::runtime_error("Cannot allocate unit test policy");}
    ::close(fd); path = pattern;
  }
  ~PolicyFile() {::unlink(path.c_str());}
  void save(const YAML::Node & node, const std::string & suffix = "")
  {std::ofstream stream(path); stream << node << suffix;}
  std::string path;
};
}  // namespace

TEST(TractionPolicy, PhysicalAndAlternateEndpointsRejectedBeforeSocket)
{
  const auto good = policy(); EXPECT_NO_THROW(validate(good));
  for (const auto & host : {"localhost", "127.0.0.2", "192.0.2.1", "0.0.0.0", "::1"}) {
    auto p = good; p.host = host; EXPECT_THROW(TractionTcp{p}, std::exception);
  }
  for (const auto & mode : {"physical_tcp", "real", "hybrid", "mock_tcp"}) {
    auto p = good; p.mode = mode; EXPECT_THROW(TractionTcp{p}, std::exception);
  }
  for (int port : {-1, 0, 502, 65536}) {auto p = good; p.port = port; EXPECT_THROW(validate(p), std::exception);}
  auto p = good; p.map_id = "approved-delta-map"; EXPECT_THROW(validate(p), std::exception);
  p = good; p.unit_id = 2; EXPECT_THROW(validate(p), std::exception);
}
TEST(TractionPolicy, MissingFixturePortFailsClosed)
{EXPECT_THROW(load_policy(TRACTION_TEST_POLICY), std::exception);}
TEST(TractionPolicy, StrictSchemaRequiresExactKeysAndNamedAxes)
{
  auto root = YAML::LoadFile(TRACTION_TEST_POLICY); root["port"] = 15030;
  PolicyFile file; file.save(root); EXPECT_NO_THROW(load_policy(file.path));
  root["approved"] = true; file.save(root); EXPECT_THROW(load_policy(file.path), std::exception);
  root.remove("approved"); root.remove("ack_timeout"); file.save(root);
  EXPECT_THROW(load_policy(file.path), std::exception);
  root = YAML::LoadFile(TRACTION_TEST_POLICY); root["port"] = 15030;
  root["axes"]["front_left_wheel_joint"]["unused"] = 1; file.save(root);
  EXPECT_THROW(load_policy(file.path), std::exception);
  root = YAML::LoadFile(TRACTION_TEST_POLICY); root["port"] = 15030;
  root["axes"].remove("rear_left_wheel_joint"); file.save(root);
  EXPECT_THROW(load_policy(file.path), std::exception);
}
TEST(TractionPolicy, DuplicateKeysAndUnknownSchemaAreRejected)
{
  auto root = YAML::LoadFile(TRACTION_TEST_POLICY); root["port"] = 15030;
  PolicyFile file; file.save(root, "\nmode: physical_tcp\n");
  EXPECT_THROW(load_policy(file.path), std::exception);
  root["schema_version"] = 2; file.save(root); EXPECT_THROW(load_policy(file.path), std::exception);
}
TEST(TractionPolicy, InvalidTimingSignsAndScalesRejected)
{
  for (double value : {0.0, -1.0, std::numeric_limits<double>::infinity(), std::numeric_limits<double>::quiet_NaN()}) {
    auto p = policy(); p.axes[0].position_scale = value; EXPECT_THROW(validate(p), std::exception);
    p = policy(); p.command_timeout = value; EXPECT_THROW(validate(p), std::exception);
  }
  auto p = policy(); p.axes[0].encoder_sign = 0; EXPECT_THROW(validate(p), std::exception);
  p = policy(); p.io_timeout = p.ack_timeout; EXPECT_THROW(validate(p), std::exception);
  p = policy(); p.axes[0].command_scale = 1e-20; EXPECT_THROW(validate(p), std::exception);
}
TEST(TractionCodec, SignedCommandsRoundTripAndSeparateCommandSigns)
{
  auto p = policy(); p.axes[1].command_sign = -1;
  Command c{42, 17, 3, Op::velocity, {1.0, -0.5, 2.0, -2.0}};
  const auto words = encode_command(p, c);
  EXPECT_EQ(words[0], magic); EXPECT_EQ(words[6], 2u);
  const auto decoded = decode_command(p, words);
  EXPECT_EQ(decoded.session, 42u); EXPECT_EQ(decoded.sequence, 17u);
  EXPECT_EQ(decoded.velocity, c.velocity);
}
TEST(TractionCodec, InvalidVectorIsNeverClippedOrPartiallyAccepted)
{
  Command c{1, 1, 1, Op::velocity, {1, 1, 1, 1}};
  for (double value : {2.001, -2.001, std::numeric_limits<double>::quiet_NaN()}) {
    c.velocity[3] = value; EXPECT_THROW(encode_command(policy(), c), std::exception);
  }
  c.velocity = {1, 0, 0, 0}; c.op = Op::enable; EXPECT_THROW(encode_command(policy(), c), std::exception);
  c.velocity = {}; c.session = 0; EXPECT_THROW(encode_command(policy(), c), std::exception);
}
TEST(TractionCodec, QuantizationCannotExceedConfiguredEnvelope)
{
  auto p = policy(); p.axes[0].max_velocity = 0.0016;
  EXPECT_THROW(encode_command(p, (Command{42, 1, 17, Op::velocity, {0.0016, 0, 0, 0}})), std::exception);
  p.axes[0].command_scale = 0;
  EXPECT_THROW(encode_command(p, (Command{42, 1, 17, Op::velocity, {}})), std::exception);
}
TEST(TractionCodec, FeedbackFlagsAndCoherentSnapshotRequired)
{
  auto f = healthy(); f.position = {INT32_MIN, INT32_MAX, -1, 1};
  const auto words = encode_feedback(f); EXPECT_EQ(decode_feedback(words).position, f.position);
  auto w = words; ++w[33]; EXPECT_THROW(decode_feedback(w), std::exception);
  w = words; w[11] |= 16; EXPECT_THROW(decode_feedback(w), std::exception);
  w = words; w[12] |= 8; EXPECT_THROW(decode_feedback(w), std::exception);
  w = words; w[0] = 0; EXPECT_THROW(decode_feedback(w), std::exception);
}
TEST(TractionCodec, EncoderRolloverBothDirections)
{
  EXPECT_EQ(encoder_delta(INT32_MAX, INT32_MIN), 1);
  EXPECT_EQ(encoder_delta(INT32_MIN, INT32_MAX), -1);
  EXPECT_EQ(encoder_delta(-100, 100), 200);
}
TEST(TractionSession, TwoAdvancingSamplesAndExplicitFreshZeroRequired)
{
  Session session(policy(), 42); auto f = healthy();
  session.observe(f, at(1)); session.observe(f, at(1.01));
  EXPECT_EQ(session.state(), State::observing); EXPECT_FALSE(session.valid());
  f.sample = 2; session.observe(f, at(1.02)); EXPECT_EQ(session.state(), State::ready);
  EXPECT_FALSE(session.request_enable(true, at(1.02)));
  session.offer({}, 1, at(1.02), at(1.02)); EXPECT_TRUE(session.request_enable(true, at(1.02)));
  EXPECT_EQ(session.state(), State::arming); EXPECT_FALSE(session.take_command(at(1.02))->velocity[0]);
  EXPECT_EQ(session.state(), State::arming);  // Sending is not an application ACK.
}
TEST(TractionSession, StationaryEncoderWithAdvancingSampleIsValid)
{
  Armed a;
  a.f.sample = 4; a.session.observe(a.f, at(1.04));
  EXPECT_TRUE(a.session.valid()); EXPECT_EQ(a.session.position(), Wheels{});
}
TEST(TractionSession, CommandDoesNotBecomeEncoderFeedback)
{
  Armed a; a.session.offer({1, -1, 1, -1}, 2, at(1.03), at(1.03));
  EXPECT_EQ(a.session.take_command(at(1.03))->velocity[0], 1.0);
  EXPECT_EQ(a.session.velocity(), Wheels{}); EXPECT_EQ(a.session.position(), Wheels{});
}
TEST(TractionSession, MeasuredScaleAndEncoderSignAppliedOnce)
{
  auto p = policy(); p.axes[2].encoder_sign = -1; p.axes[2].position_scale = 0.002;
  p.axes[2].velocity_scale = 0.004;
  Session session(p, 42); auto f = healthy(); f.position[2] = -50; f.velocity[2] = -100;
  session.observe(f, at(1)); f.sample = 2; session.observe(f, at(1.01));
  EXPECT_DOUBLE_EQ(session.position()[2], 0.1); EXPECT_DOUBLE_EQ(session.velocity()[2], 0.4);
}
TEST(TractionSession, PerWheelFaultStopsWholeBaseAndCannotReset)
{
  Armed a; a.f.fault[1] = true; a.session.observe(a.f, at(1.03));
  EXPECT_EQ(a.session.state(), State::fault); EXPECT_FALSE(a.session.valid());
  a.f.fault[1] = false; a.f.sample = 4; a.session.observe(a.f, at(1.04));
  EXPECT_FALSE(a.session.request_enable(true, at(1.04)));
}
TEST(TractionSession, InvalidLimitNonzeroBeforeArmAndOldGenerationLatch)
{
  Session session(policy(), 42); session.offer({0, 0, 0, 0.1}, 1, at(1), at(1));
  EXPECT_EQ(session.state(), State::fault);
  Armed a; a.session.offer({0, 0, 2.01, 0}, 2, at(1.03), at(1.03)); EXPECT_EQ(a.session.state(), State::fault);
  Armed b; b.session.offer({}, 1, at(1.03), at(1.03)); EXPECT_EQ(b.session.state(), State::fault);
}
TEST(TractionSession, RepeatedFeedbackCannotRenewAcquisitionDeadline)
{
  Armed a; a.session.observe(a.f, at(1.10)); a.session.observe(a.f, at(1.23));
  EXPECT_EQ(a.session.state(), State::fault);
  EXPECT_NE(a.session.reason().find("acquisition"), std::string::npos);
}
TEST(TractionSession, RepeatedOfferTimestampCannotRenewCommandLease)
{
  Armed a; a.session.offer({}, 2, at(1.01), at(1.18));
  EXPECT_EQ(a.session.state(), State::fault);
  Armed b; b.session.tick(at(1.17)); EXPECT_EQ(b.session.state(), State::fault);
}
TEST(TractionSession, LostApplicationAckIsNotSuccessAndIsNeverResent)
{
  Armed a; a.session.offer({1, 1, 1, 1}, 2, at(1.03), at(1.03));
  ASSERT_TRUE(a.session.take_command(at(1.03)));
  EXPECT_FALSE(a.session.take_command(at(1.04)));
  a.session.offer({}, 3, at(1.14), at(1.14));
  a.f.sample = 4; a.session.observe(a.f, at(1.14)); a.session.tick(at(1.16));
  EXPECT_EQ(a.session.state(), State::fault); EXPECT_NE(a.session.reason().find("ACK"), std::string::npos);
}
TEST(TractionSession, ForeignSessionFutureAckAndInconsistentEnableFail)
{
  for (int scenario : {0, 1, 2}) {
    Armed a; a.session.offer({}, 2, at(1.03), at(1.03));
    auto command = a.session.take_command(at(1.03)); ASSERT_TRUE(command);
    a.f.sample = 4; a.f.ack = command->sequence;
    if (scenario == 0) {a.f.session = 99;}
    if (scenario == 1) {++a.f.ack;}
    if (scenario == 2) {a.f.enabled = false; a.f.active.fill(false);}
    a.session.observe(a.f, at(1.04)); EXPECT_EQ(a.session.state(), State::fault);
  }
}
TEST(TractionSession, RebootWrongVersionAndUnexpectedEnableReject)
{
  for (int scenario : {0, 1, 2, 3}) {
    Armed a;
    if (scenario == 0) {++a.f.boot;}
    if (scenario == 1) {++a.f.program_version;}
    if (scenario == 2) {a.f.sample = 1;}
    if (scenario == 3) {a.f.estop = true;}
    a.session.observe(a.f, at(1.03)); EXPECT_EQ(a.session.state(), State::fault);
  }
  Session session(policy(), 42); auto f = healthy(); f.enabled = true; f.active.fill(true);
  session.observe(f, at(1)); EXPECT_EQ(session.state(), State::fault);
}
TEST(TractionSession, EncoderDiscontinuityFailsRatherThanReanchoring)
{
  Armed a; a.f.sample = 4; a.f.position[0] = 100000;
  a.session.observe(a.f, at(1.03)); EXPECT_EQ(a.session.state(), State::fault);
}
TEST(TractionSession, EncoderRolloverPreservesMeasuredContinuousPosition)
{
  Session session(policy(), 42); auto f = healthy(); f.position[0] = INT32_MAX;
  session.observe(f, at(1)); const double initial = session.position()[0];
  f.sample = 2; f.position[0] = INT32_MIN; session.observe(f, at(1.01));
  EXPECT_TRUE(session.valid()); EXPECT_NEAR(session.position()[0] - initial, 0.001, 1e-9);
}
TEST(TractionSession, NumericOverflowNeverBecomesValidMeasuredState)
{
  auto p = policy(); p.axes[0].position_scale = std::numeric_limits<double>::max();
  Session session(p, 42); auto f = healthy(); f.position[0] = 3;
  session.observe(f, at(1)); EXPECT_EQ(session.state(), State::fault); EXPECT_FALSE(session.valid());
}
TEST(TractionSession, DisarmRequiresMatchingAckAndDoesNotAutoRearm)
{
  Armed a; ASSERT_TRUE(a.session.request_enable(false, at(1.03)));
  auto stop = a.session.take_command(at(1.03)); ASSERT_TRUE(stop); EXPECT_EQ(stop->op, Op::inhibit);
  EXPECT_EQ(a.session.state(), State::disarming);
  a.f.ack = stop->sequence; a.f.sample = 4; a.f.enabled = false; a.f.active.fill(false);
  a.session.observe(a.f, at(1.04)); EXPECT_EQ(a.session.state(), State::ready);
  EXPECT_FALSE(a.session.take_command(at(1.05)));
}
TEST(TractionSession, EmergencyInhibitNeverClearsFaultOrImpliesStopped)
{
  Armed a; a.session.fail("test failure"); const auto stop = a.session.emergency_inhibit();
  EXPECT_EQ(stop.op, Op::inhibit); EXPECT_EQ(stop.velocity, Wheels{});
  EXPECT_EQ(a.session.state(), State::fault); EXPECT_FALSE(a.session.valid());
}
