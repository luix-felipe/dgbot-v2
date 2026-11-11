#include "dgbot_navigation/offline_guard.hpp"
#include <gtest/gtest.h>

namespace o = dgbot_navigation::offline;
namespace
{
constexpr std::int64_t epoch = 10000000000LL;
const std::string uuid(32, 'a');
o::Policy policy() {return {0.5, 0.5, 0.05, 0.3, 0.25, 0.2, 0.5};}
void evidence(o::Guard & guard, std::int64_t offset, double wall)
{
  for (const auto * name : o::inputs) {guard.evidence(name, epoch+offset, true, "fixture", epoch+offset, wall);}
}
void ready(o::Guard & guard)
{
  evidence(guard, 0, 100); guard.lease(1, "IDLE", "", epoch, "client", epoch, 100);
  evidence(guard, 10000000, 100.01);
  guard.lease(2, "IDLE", "", epoch+10000000, "client", epoch+10000000, 100.01);
}
void active(o::Guard & guard)
{
  ready(guard); ASSERT_TRUE(guard.enable(true, epoch+20000000, 100.02));
  guard.lease(3, "WAITING", "", epoch+30000000, "client", epoch+30000000, 100.03);
  guard.lease(4, "ACTIVE", uuid, epoch+40000000, "client", epoch+40000000, 100.04);
}
}  // namespace

TEST(OfflineGuard, InvalidPolicyFailsBeforeAnyIO)
{
  auto p = policy(); p.max_gap = 0; EXPECT_THROW(o::Guard{p}, std::invalid_argument);
  p = policy(); p.command_timeout = NAN; EXPECT_THROW(o::Guard{p}, std::invalid_argument);
  p = policy(); p.max_linear = 99; EXPECT_THROW(o::Guard{p}, std::invalid_argument);
}
TEST(OfflineGuard, StartsDisarmedAndCannotEnableWithoutInputs)
{
  o::Guard g(policy()); EXPECT_FALSE(g.enable(true, epoch, 100));
  const auto d = g.tick(epoch, 100); EXPECT_FALSE(d.ready); EXPECT_DOUBLE_EQ(d.output.x, 0);
}
TEST(OfflineGuard, HealthyDataNeverAutoEnables)
{
  o::Guard g(policy()); ready(g); EXPECT_FALSE(g.tick(epoch+20000000, 100.02).ready);
  EXPECT_TRUE(g.enable(true, epoch+20000000, 100.02)); EXPECT_TRUE(g.tick(epoch+20000000, 100.02).ready);
}
TEST(OfflineGuard, IdleAndWaitingAlwaysProduceZero)
{
  o::Guard g(policy()); ready(g); ASSERT_TRUE(g.enable(true, epoch+20000000, 100.02));
  g.intent({0.1, 0, 0}, epoch+30000000, true, "nav", epoch+30000000, 100.03);
  EXPECT_EQ(g.tick(epoch+30000000, 100.03).output.x, 0);
  g.lease(3, "WAITING", "", epoch+40000000, "client", epoch+40000000, 100.04);
  EXPECT_EQ(g.tick(epoch+40000000, 100.04).output.x, 0);
}
TEST(OfflineGuard, PreservesFreshIntentStampAndLateralVelocity)
{
  o::Guard g(policy()); active(g);
  g.intent({0, 0.1, 0.2}, epoch+50000000, true, "nav", epoch+50000000, 100.05);
  const auto d = g.tick(epoch+60000000, 100.06);
  EXPECT_TRUE(d.ready); EXPECT_DOUBLE_EQ(d.output.y, 0.1); EXPECT_EQ(d.stamp, epoch+50000000);
}
TEST(OfflineGuard, CoupledPlanarNormRejectsOversizedDiagonal)
{
  o::Guard g(policy()); active(g);
  g.intent({0.19, 0.19, 0}, epoch+50000000, true, "nav", epoch+50000000, 100.05);
  EXPECT_FALSE(g.tick(epoch+50000000, 100.05).fault.empty());
}
TEST(OfflineGuard, RejectsNanAndWrongFrame)
{
  o::Guard g(policy()); active(g);
  g.intent({NAN, 0, 0}, epoch+50000000, true, "nav", epoch+50000000, 100.05);
  EXPECT_FALSE(g.tick(epoch+50000000, 100.05).ready);
  o::Guard other(policy()); active(other);
  other.intent({0.1, 0, 0}, epoch+50000000, false, "nav", epoch+50000000, 100.05);
  EXPECT_FALSE(other.tick(epoch+50000000, 100.05).fault.empty());
}
TEST(OfflineGuard, OldIntentCannotCrossArmOrGoalBoundary)
{
  o::Guard g(policy()); active(g);
  g.intent({0.1, 0, 0}, epoch+35000000, true, "nav", epoch+50000000, 100.05);
  EXPECT_EQ(g.tick(epoch+50000000, 100.05).fault, "invalid_or_pretransition_intent");
}
TEST(OfflineGuard, MissingNewIntentExpiresAfterGoalAcceptance)
{
  o::Guard g(policy()); active(g); evidence(g, 310000000, 100.31);
  g.lease(5, "ACTIVE", uuid, epoch+310000000, "client", epoch+310000000, 100.31);
  EXPECT_EQ(g.tick(epoch+310000000, 100.31).fault, "waiting_for_new_intent_timeout");
}
TEST(OfflineGuard, ExpiredIntentCannotBeRestampedByGuard)
{
  o::Guard g(policy()); active(g);
  g.intent({0.1, 0, 0}, epoch+50000000, true, "nav", epoch+50000000, 100.05);
  evidence(g, 310000000, 100.31);
  g.lease(5, "ACTIVE", uuid, epoch+310000000, "client", epoch+310000000, 100.31);
  const auto d = g.tick(epoch+310000000, 100.31);
  EXPECT_EQ(d.fault, "intent_expired"); EXPECT_DOUBLE_EQ(d.output.x, 0);
}
TEST(OfflineGuard, ClientDeathStopsEvenWithFreshNavIntentAndEvidence)
{
  o::Guard g(policy()); active(g); evidence(g, 400000000, 100.4);
  g.intent({0.1, 0, 0}, epoch+400000000, true, "nav", epoch+400000000, 100.4);
  const auto d = g.tick(epoch+400000000, 100.4);
  EXPECT_EQ(d.fault, "mission_lease_expired"); EXPECT_FALSE(d.ready); EXPECT_EQ(d.output.x, 0);
}
TEST(OfflineGuard, RepeatedLeaseSequenceCannotRefreshLiveness)
{
  o::Guard g(policy()); active(g);
  g.lease(4, "ACTIVE", uuid, epoch+50000000, "client", epoch+50000000, 100.05);
  EXPECT_EQ(g.tick(epoch+50000000, 100.05).fault, "invalid_mission_lease");
}
TEST(OfflineGuard, RepeatedAcquisitionFaultsImmediately)
{
  o::Guard g(policy()); active(g);
  g.evidence("imu", epoch+10000000, true, "fixture", epoch+50000000, 100.05);
  EXPECT_EQ(g.tick(epoch+50000000, 100.05).fault, "invalid_evidence:imu");
}
TEST(OfflineGuard, PublisherChangeCannotBeResetIntoHealthyState)
{
  o::Guard g(policy()); ready(g);
  g.evidence("imu", epoch+20000000, true, "other", epoch+20000000, 100.02);
  EXPECT_EQ(g.tick(epoch+20000000, 100.02).fault, "publisher_changed_restart_required");
  EXPECT_FALSE(g.reset(epoch+20000000, 100.02));
}
TEST(OfflineGuard, LostEvidenceDoesNotAutoResumeWhenCallbacksReturn)
{
  o::Guard g(policy()); active(g); g.tick(epoch+600000000, 100.6);
  evidence(g, 700000000, 100.7);
  g.lease(5, "IDLE", "", epoch+700000000, "client", epoch+700000000, 100.7);
  EXPECT_FALSE(g.tick(epoch+700000000, 100.7).ready);
  EXPECT_TRUE(g.reset(epoch+700000000, 100.7)); EXPECT_FALSE(g.tick(epoch+700000000, 100.7).ready);
  EXPECT_TRUE(g.enable(true, epoch+710000000, 100.71));
}
TEST(OfflineGuard, CompleteAndCancelDisarmWithoutInventingPhysicalStop)
{
  for (const auto * phase : {"COMPLETE", "CANCELLED"}) {
    o::Guard g(policy()); active(g);
    g.lease(5, phase, "", epoch+50000000, "client", epoch+50000000, 100.05);
    const auto d = g.tick(epoch+50000000, 100.05);
    EXPECT_FALSE(d.enabled); EXPECT_TRUE(d.fault.empty()); EXPECT_EQ(d.output.yaw, 0);
  }
}
TEST(OfflineGuard, InvalidUuidOrUnexpectedGoalSwitchIsRejected)
{
  o::Guard g(policy()); active(g);
  g.lease(5, "ACTIVE", "not-a-uuid", epoch+50000000, "client", epoch+50000000, 100.05);
  EXPECT_FALSE(g.tick(epoch+50000000, 100.05).fault.empty());
  o::Guard other(policy()); active(other);
  other.lease(5, "ACTIVE", std::string(32, 'b'), epoch+50000000, "client", epoch+50000000, 100.05);
  EXPECT_EQ(other.tick(epoch+50000000, 100.05).fault, "goal_changed_without_waiting");
}
TEST(OfflineGuard, DisableAndEnableCannotReplayAnActiveGoal)
{
  o::Guard g(policy()); active(g); EXPECT_TRUE(g.enable(false, epoch+50000000, 100.05));
  EXPECT_FALSE(g.enable(true, epoch+50000000, 100.05));
  EXPECT_EQ(g.tick(epoch+50000000, 100.05).output.x, 0);
}
TEST(OfflineGuard, NewGoalClearsPreviousIntent)
{
  o::Guard g(policy()); active(g);
  g.intent({0.1, 0, 0}, epoch+50000000, true, "nav", epoch+50000000, 100.05);
  g.lease(5, "WAITING", "", epoch+60000000, "client", epoch+60000000, 100.06);
  g.lease(6, "ACTIVE", std::string(32, 'b'), epoch+70000000, "client", epoch+70000000, 100.07);
  EXPECT_EQ(g.tick(epoch+70000000, 100.07).output.x, 0);
}
