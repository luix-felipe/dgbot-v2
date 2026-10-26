#include "traction_fixture.hpp"
#include <gtest/gtest.h>

using namespace dgbot_hardware::traction;
using namespace traction_test;
namespace
{
class Feeder
{
public:
  explicit Feeder(Worker & worker) : worker_(worker), thread_([this] {
      while (!quit_) {
        Wheels value;
        {std::lock_guard<std::mutex> lock(mutex_); value = command_;}
        worker_.offer(value, Clock::now());
        std::this_thread::sleep_for(std::chrono::milliseconds(5));
      }
    }) {}
  ~Feeder() {stop();}
  void set(Wheels command) {std::lock_guard<std::mutex> lock(mutex_); command_ = command;}
  void stop() {quit_ = true; if (thread_.joinable()) {thread_.join();}}
private:
  Worker & worker_;
  std::atomic<bool> quit_{false};
  std::mutex mutex_;
  Wheels command_{};
  std::thread thread_;
};
bool state_is(Worker & worker, State state)
{Snapshot s; return worker.snapshot(s) && s.state == state;}
}  // namespace

TEST(TractionRuntime, StartupOnlyReadsAndDoesNotArm)
{
  Fixture fixture; Worker worker(fixture.settings()); ASSERT_TRUE(worker.start());
  EXPECT_TRUE(state_is(worker, State::ready)); EXPECT_FALSE(fixture.state().enabled);
  EXPECT_TRUE(fixture.writes().empty()); EXPECT_FALSE(worker.set_enabled(true));
  worker.stop(); EXPECT_TRUE(fixture.writes().empty()); EXPECT_FALSE(worker.start());
}
TEST(TractionRuntime, CommandFeedbackAndAcknowledgedDisarm)
{
  Fixture fixture; Worker worker(fixture.settings()); ASSERT_TRUE(worker.start());
  Feeder feeder(worker); ASSERT_TRUE(eventually([&] {return worker.set_enabled(true);}));
  feeder.set({0.5, -0.5, 1.0, -1.0});
  ASSERT_TRUE(eventually([&] {
    Snapshot s; return worker.snapshot(s) && s.velocity == Wheels{0.5, -0.5, 1.0, -1.0};
  }));
  Snapshot s; ASSERT_TRUE(eventually([&] {return worker.snapshot(s);}));
  EXPECT_NE(s.position[0], 0.0); EXPECT_EQ(s.state, State::armed);
  feeder.set({}); ASSERT_TRUE(worker.set_enabled(false));
  EXPECT_TRUE(state_is(worker, State::ready)); EXPECT_FALSE(fixture.state().enabled);
}
TEST(TractionRuntime, MeasuredEncoderIsNotMirroredCommand)
{
  Fixture fixture; fixture.measured({0.25, -0.25, 0.1, -0.1});
  Worker worker(fixture.settings()); ASSERT_TRUE(worker.start());
  Feeder feeder(worker); ASSERT_TRUE(eventually([&] {return worker.set_enabled(true);}));
  feeder.set({1, 1, 1, 1});
  ASSERT_TRUE(eventually([&] {return fixture.writes().size() >= 4;}));
  Snapshot s; ASSERT_TRUE(eventually([&] {return worker.snapshot(s);}));
  EXPECT_EQ(s.velocity, (Wheels{0.25, -0.25, 0.1, -0.1}));
  EXPECT_NE(s.velocity, (Wheels{1, 1, 1, 1}));
}
TEST(TractionRuntime, ControllerFreezeExpiresDespiteConnectedWorker)
{
  Fixture fixture; Worker worker(fixture.settings()); ASSERT_TRUE(worker.start());
  Feeder feeder(worker); ASSERT_TRUE(eventually([&] {return worker.set_enabled(true);}));
  feeder.set({1, 1, 1, 1}); ASSERT_TRUE(eventually([&] {return fixture.state().velocity[0] == 1000;}));
  feeder.stop();
  ASSERT_TRUE(eventually([&] {return state_is(worker, State::fault);}));
  EXPECT_TRUE(eventually([&] {return !fixture.state().enabled;}));
  EXPECT_NE(worker.reason().find("generation"), std::string::npos);
  EXPECT_FALSE(worker.set_enabled(true));
}
TEST(TractionRuntime, PlcLeaseExpiresWhenClientDisappears)
{
  Fixture fixture;
  {
    TractionTcp tcp(fixture.settings()); tcp.connect();
    tcp.write({42, 1, 17, Op::enable, {}});
    tcp.write({42, 2, 17, Op::velocity, {1, 1, 1, 1}});
    ASSERT_TRUE(fixture.state().enabled);
  }
  EXPECT_TRUE(eventually([&] {return !fixture.state().enabled;}));
  EXPECT_TRUE(eventually([&] {return fixture.state().velocity[0] == 0;}));
}
TEST(TractionRuntime, RepeatedCommandOrReadsDoNotRenewPlcLease)
{
  Fixture fixture; TractionTcp tcp(fixture.settings()); tcp.connect();
  tcp.write({42, 1, 17, Op::enable, {}});
  Command c{42, 2, 17, Op::velocity, {1, 1, 1, 1}}; tcp.write(c);
  ASSERT_TRUE(eventually([&] {
    tcp.write(c); (void)tcp.read(); return !fixture.state().enabled;
  }));
  EXPECT_FALSE(fixture.state().enabled);
}
TEST(TractionRuntime, LostEnableApplicationAckReturnsFailure)
{
  Fixture fixture; Worker worker(fixture.settings()); ASSERT_TRUE(worker.start());
  Feeder feeder(worker); ASSERT_TRUE(eventually([&] {return worker.offer({}, Clock::now());}));
  fixture.fault(Fault::lost_ack);
  EXPECT_FALSE(worker.set_enabled(true));
  ASSERT_TRUE(eventually([&] {return state_is(worker, State::fault);}));
  EXPECT_NE(worker.reason().find("ACK"), std::string::npos);
  int enables = 0;
  for (const auto & c : fixture.writes()) {if (c.op == Op::enable) {++enables;}}
  EXPECT_EQ(enables, 1); EXPECT_TRUE(eventually([&] {return !fixture.state().enabled;}));
}
TEST(TractionRuntime, ModbusSuccessWithoutApplicationDoesNotArm)
{
  Fixture fixture; Worker worker(fixture.settings()); ASSERT_TRUE(worker.start());
  Feeder feeder(worker); fixture.fault(Fault::ignore_writes);
  // Ensure the first zero has reached the worker before making the request.
  std::this_thread::sleep_for(std::chrono::milliseconds(30));
  EXPECT_FALSE(worker.set_enabled(true));
  EXPECT_TRUE(eventually([&] {return state_is(worker, State::fault);}));
  EXPECT_FALSE(fixture.state().enabled);
}
class TractionFault : public ::testing::TestWithParam<Fault> {};
TEST_P(TractionFault, FaultInhibitsAllAxesAndNeverReconnectsOrRearms)
{
  Fixture fixture; Worker worker(fixture.settings()); ASSERT_TRUE(worker.start());
  Feeder feeder(worker); ASSERT_TRUE(eventually([&] {return worker.set_enabled(true);}));
  feeder.set({0.5, 0.5, 0.5, 0.5});
  ASSERT_TRUE(eventually([&] {return fixture.state().velocity[0] == 500;}));
  fixture.fault(GetParam());
  ASSERT_TRUE(eventually([&] {return state_is(worker, State::fault);}));
  EXPECT_TRUE(eventually([&] {return !fixture.state().enabled;}));
  fixture.fault(Fault::none);
  EXPECT_FALSE(worker.set_enabled(true)); EXPECT_TRUE(state_is(worker, State::fault));
  Snapshot snapshot; ASSERT_TRUE(eventually([&] {return worker.snapshot(snapshot);}));
  EXPECT_FALSE(snapshot.valid);
}
INSTANTIATE_TEST_SUITE_P(Loopback, TractionFault, ::testing::Values(
    Fault::frozen, Fault::estop, Fault::drive, Fault::reboot, Fault::version,
    Fault::disconnect, Fault::torn, Fault::slow));

TEST(TractionRuntime, StopOnUnknownConnectionDoesNotReportSuccess)
{
  Fixture fixture; Worker worker(fixture.settings()); ASSERT_TRUE(worker.start());
  Feeder feeder(worker); ASSERT_TRUE(eventually([&] {return worker.set_enabled(true);}));
  fixture.fault(Fault::disconnect);
  EXPECT_FALSE(worker.set_enabled(false));
  EXPECT_TRUE(eventually([&] {return state_is(worker, State::fault);}));
}
TEST(TractionRuntime, OutOfEnvelopeCommandInhibitsInsteadOfClipping)
{
  Fixture fixture; Worker worker(fixture.settings()); ASSERT_TRUE(worker.start());
  Feeder feeder(worker); ASSERT_TRUE(eventually([&] {return worker.set_enabled(true);}));
  feeder.set({0.5, 0.5, 3, 0.5});
  EXPECT_TRUE(eventually([&] {return state_is(worker, State::fault);}));
  for (const auto & c : fixture.writes()) {
    EXPECT_NE(c.velocity, (Wheels{0.5, 0.5, 2, 0.5}));
  }
}
