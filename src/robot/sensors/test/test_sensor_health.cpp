#include "dgbot_sensors/health.hpp"

#include <cmath>
#include <cstring>
#include <limits>

#include <gtest/gtest.h>

namespace h = dgbot_sensors::health;
namespace
{
h::Policy policy()
{return {1.0, 0.5, 0.05, 1.0, 200.0, 0.9, 0.5, 0.1, 5.0, 9, 8, 4, 1048576, "rgb8", "16UC1"};}
sensor_msgs::msg::LaserScan scan()
{
  sensor_msgs::msg::LaserScan msg;
  msg.angle_min = -0.4F; msg.angle_max = 0.4F; msg.angle_increment = 0.1F;
  msg.time_increment = 0.001F; msg.scan_time = 0.1F;
  msg.range_min = 0.1F; msg.range_max = 5.0F; msg.ranges.assign(9, 1.0F);
  return msg;
}
sensor_msgs::msg::Imu imu()
{
  sensor_msgs::msg::Imu msg; msg.orientation_covariance[0] = -1;
  msg.linear_acceleration.z = 9.81;
  for (const int i : {0, 4, 8}) {
    msg.angular_velocity_covariance[i] = 0.001; msg.linear_acceleration_covariance[i] = 0.01;
  }
  return msg;
}
sensor_msgs::msg::Image depth(bool big = false, bool floating = false)
{
  sensor_msgs::msg::Image msg; msg.width = 8; msg.height = 4;
  msg.encoding = floating ? "32FC1" : "16UC1"; msg.is_bigendian = big;
  const unsigned bytes = floating ? 4 : 2;
  msg.step = msg.width*bytes + 4; msg.data.resize(msg.height*msg.step);
  std::uint32_t bits = 1000;
  if (floating) {const float meters = 1.0F; std::memcpy(&bits, &meters, sizeof(meters));}
  for (unsigned row = 0; row < msg.height; ++row) {
    for (unsigned col = 0; col < msg.width; ++col) {
      for (unsigned byte = 0; byte < bytes; ++byte) {
        msg.data[row*msg.step+col*bytes+byte] = (bits >> (8*(big ? bytes-1-byte : byte))) & 0xff;
      }
    }
  }
  return msg;
}
sensor_msgs::msg::CameraInfo calibration()
{
  sensor_msgs::msg::CameraInfo msg; msg.width = 8; msg.height = 4;
  msg.header.frame_id = "optical"; msg.distortion_model = "plumb_bob";
  msg.d.assign(5, 0.0); msg.k = {4, 0, 3.5, 0, 4, 1.5, 0, 0, 1};
  msg.r = {1, 0, 0, 0, 1, 0, 0, 0, 1};
  msg.p = {4, 0, 3.5, 0, 0, 4, 1.5, 0, 0, 0, 1, 0}; return msg;
}
tf2_msgs::msg::TFMessage tf()
{
  tf2_msgs::msg::TFMessage msg; geometry_msgs::msg::TransformStamped edge;
  edge.header.frame_id = "base"; edge.child_frame_id = "sensor";
  edge.transform.rotation.w = 1; msg.transforms.push_back(edge); return msg;
}
void ready(h::Stream & stream)
{
  stream.observe(10000000000LL, 10.0, 100.0, true, {true, "ok"});
  stream.observe(10100000000LL, 10.1, 100.1, true, {true, "ok"});
}
}  // namespace

TEST(Policy, RequiresFiniteBoundedExplicitValues)
{
  auto p = policy(); EXPECT_NO_THROW(h::validate(p));
  p.max_gap = 0; EXPECT_THROW(h::validate(p), std::invalid_argument);
  p = policy(); p.max_age = std::nan(""); EXPECT_THROW(h::validate(p), std::invalid_argument);
  p = policy(); p.scan_samples = 1000000; EXPECT_THROW(h::validate(p), std::invalid_argument);
  p = policy(); p.width = 5000; EXPECT_THROW(h::validate(p), std::invalid_argument);
  p = policy(); p.depth_encoding = "mono16"; EXPECT_THROW(h::validate(p), std::invalid_argument);
}
TEST(Scan, AcceptsGeometryAndRep117WithoutMutatingMissingRays)
{
  auto msg = scan(); EXPECT_TRUE(h::scan(msg, policy()).usable);
  msg.ranges[0] = std::numeric_limits<float>::infinity();
  msg.ranges[1] = -std::numeric_limits<float>::infinity(); EXPECT_TRUE(h::scan(msg, policy()).usable);
  msg.ranges[2] = std::nanf(""); EXPECT_FALSE(h::scan(msg, policy()).usable);
  EXPECT_TRUE(std::isnan(msg.ranges[2]));
}
TEST(Scan, RejectsPartialRotationAndNonfiniteMetadata)
{
  auto msg = scan(); msg.ranges.pop_back(); EXPECT_FALSE(h::scan(msg, policy()).usable);
  msg = scan(); msg.angle_max += 0.1F; EXPECT_FALSE(h::scan(msg, policy()).usable);
  msg = scan(); msg.time_increment = 0.02F; EXPECT_FALSE(h::scan(msg, policy()).usable);
  msg = scan(); msg.scan_time = std::nanf(""); EXPECT_FALSE(h::scan(msg, policy()).usable);
}
TEST(Scan, RejectsOutOfRangeFiniteValuesAndBadIntensities)
{
  auto msg = scan(); msg.ranges[0] = 6; EXPECT_FALSE(h::scan(msg, policy()).usable);
  msg = scan(); msg.intensities.assign(3, 1); EXPECT_FALSE(h::scan(msg, policy()).usable);
  msg.intensities.assign(9, std::nanf("")); EXPECT_FALSE(h::scan(msg, policy()).usable);
}
TEST(Imu, SupportsUnavailableOrientationWithoutInventingYaw)
{
  auto msg = imu(); msg.orientation.w = std::nan(""); EXPECT_TRUE(h::imu(msg).usable);
  msg.orientation_covariance[0] = 0; EXPECT_FALSE(h::imu(msg).usable);
  msg.orientation.w = 1;
  for (int i : {0, 4, 8}) {msg.orientation_covariance[i] = 0.1;}
  EXPECT_TRUE(h::imu(msg).usable);
}
TEST(Imu, RejectsUnknownNonfiniteAndNonPsdRequiredCovariances)
{
  auto msg = imu(); msg.angular_velocity_covariance.fill(0); EXPECT_FALSE(h::imu(msg).usable);
  msg = imu(); msg.angular_velocity.z = std::nan(""); EXPECT_FALSE(h::imu(msg).usable);
  msg = imu(); msg.linear_acceleration_covariance[0] = -1; EXPECT_FALSE(h::imu(msg).usable);
  msg = imu(); msg.angular_velocity_covariance[1] = 1; msg.angular_velocity_covariance[3] = 1;
  EXPECT_FALSE(h::imu(msg).usable);
}
TEST(Image, HandlesMillimetersEndiannessAndRowPadding)
{
  EXPECT_TRUE(h::image(depth(false), policy(), true).usable);
  EXPECT_TRUE(h::image(depth(true), policy(), true).usable);
  auto p = policy(); p.depth_min = 1.5; EXPECT_FALSE(h::image(depth(), p, true).usable);
}
TEST(Image, HandlesFloatMetersInBothByteOrders)
{
  auto p = policy(); p.depth_encoding = "32FC1";
  EXPECT_TRUE(h::image(depth(false, true), p, true).usable);
  EXPECT_TRUE(h::image(depth(true, true), p, true).usable);
}
TEST(Image, RejectsTruncationWrongEncodingAndOversizedWork)
{
  auto msg = depth(); msg.data.pop_back(); EXPECT_FALSE(h::image(msg, policy(), true).usable);
  msg = depth(); msg.step = 1; EXPECT_FALSE(h::image(msg, policy(), true).usable);
  msg = depth(); msg.encoding = "32FC1"; EXPECT_FALSE(h::image(msg, policy(), true).usable);
  msg = depth(); auto p = policy(); p.max_bytes = 1; EXPECT_FALSE(h::image(msg, p, true).usable);
}
TEST(Image, InvalidDepthDoesNotBecomeFreeSpace)
{
  auto msg = depth(); std::fill(msg.data.begin(), msg.data.end(), 0);
  EXPECT_FALSE(h::image(msg, policy(), true).usable);
}
TEST(Stream, StartsInvalidAndNeedsTwoAdvancingSamples)
{
  h::Stream stream(policy()); EXPECT_FALSE(stream.check(10, 100).usable);
  stream.observe(10000000000LL, 10, 100, true, {true, "ok"});
  EXPECT_EQ(stream.check(10, 100).reason, "waiting_for_rate");
  stream.observe(10100000000LL, 10.1, 100.1, true, {true, "ok"});
  EXPECT_TRUE(stream.check(10.1, 100.1).usable);
}
TEST(Stream, RepeatedAndRegressedStampNeverRefreshesAcquisition)
{
  h::Stream stream(policy()); ready(stream);
  stream.observe(10100000000LL, 10.2, 100.2, true, {true, "ok"});
  EXPECT_FALSE(stream.check(10.2, 100.2).usable); EXPECT_NEAR(stream.age(10.2), 0.1, 1e-8);
  EXPECT_NEAR(stream.gap(100.2), 0.1, 1e-8);
  stream.observe(10000000000LL, 10.3, 100.3, true, {true, "ok"});
  EXPECT_EQ(stream.rejected(), 2U);
}
TEST(Stream, RejectsStaleFutureAndMalformedClock)
{
  h::Stream stream(policy());
  stream.observe(10000000000LL, 12, 100, true, {true, "ok"});
  EXPECT_EQ(stream.check(12, 100).reason, "acquisition_stale");
  stream.observe(13000000000LL, 12, 100, true, {true, "ok"});
  EXPECT_EQ(stream.check(12, 100).reason, "stamp_in_future");
  stream.observe(0, 12, 100, true, {true, "ok"}); EXPECT_FALSE(stream.check(12, 100).usable);
}
TEST(Stream, LastRayCannotBeAcquiredInFuture)
{
  h::Stream stream(policy());
  stream.observe(10000000000LL, 10, 100, true, {true, "ok"}, 0.2);
  EXPECT_EQ(stream.check(10, 100).reason, "stamp_in_future");
}
TEST(Stream, WrongFrameOrInvalidContentDoesNotRefreshValidArrival)
{
  h::Stream stream(policy()); ready(stream);
  stream.observe(10200000000LL, 10.2, 100.2, false, {true, "ok"});
  EXPECT_EQ(stream.check(10.2, 100.2).reason, "frame_mismatch");
  stream.observe(10300000000LL, 10.3, 100.3, true, {false, "invalid_content"});
  EXPECT_NEAR(stream.gap(100.3), 0.2, 1e-8);
}
TEST(Stream, DetectsFrozenRosClockAndWallTimeInterruption)
{
  h::Stream stream(policy()); ready(stream);
  EXPECT_EQ(stream.check(10.1, 100.7).reason, "arrival_timeout");
  EXPECT_EQ(stream.check(12, 100.2).reason, "acquisition_stale");
  EXPECT_EQ(stream.check(9, 100.2).reason, "clock_regressed");
}
TEST(Stream, RequiresRateWithinProfileAndCanRecoverOnNewData)
{
  h::Stream stream(policy()); ready(stream);
  stream.observe(10101000000LL, 10.101, 100.101, true, {true, "ok"});
  EXPECT_EQ(stream.check(10.101, 100.101).reason, "rate_outside_profile");
  stream.observe(10200000000LL, 10.2, 100.2, true, {true, "ok"});
  EXPECT_TRUE(stream.check(10.2, 100.2).usable);
}
TEST(Calibration, PersistentOldStampIsNotAStaleMeasurement)
{
  h::Calibration state; EXPECT_FALSE(state.check().usable);
  auto msg = calibration(); msg.header.stamp.sec = 1;
  state.observe(msg, policy(), "optical"); EXPECT_TRUE(state.check().usable);
  msg.header.stamp.sec = 100; state.observe(msg, policy(), "optical"); EXPECT_TRUE(state.check().usable);
}
TEST(Calibration, RejectsUncalibratedProfileAndFrame)
{
  h::Calibration state; auto msg = calibration(); msg.k[0] = 0;
  state.observe(msg, policy(), "optical"); EXPECT_FALSE(state.check().usable);
  msg = calibration(); state.observe(msg, policy(), "wrong"); EXPECT_FALSE(state.check().usable);
}
TEST(Calibration, ChangedIntrinsicsAreLatchedUntilExplicitNewSession)
{
  h::Calibration state; auto msg = calibration(); state.observe(msg, policy(), "optical");
  msg.k[0] += 1; state.observe(msg, policy(), "optical"); EXPECT_FALSE(state.check().usable);
  msg = calibration(); state.observe(msg, policy(), "optical"); EXPECT_FALSE(state.check().usable);
  h::Calibration next; next.observe(msg, policy(), "optical"); EXPECT_TRUE(next.check().usable);
}
TEST(Calibration, InvalidProfileChangesCannotSilentlyRestoreAnOldSession)
{
  h::Calibration state; auto msg = calibration(); state.observe(msg, policy(), "optical");
  msg.width = 16; state.observe(msg, policy(), "optical");
  msg = calibration(); state.observe(msg, policy(), "optical");
  EXPECT_EQ(state.check().reason, "calibration_changed_restart_required");
}
TEST(Calibration, RejectsUnitDeterminantShearAsRotation)
{
  h::Calibration state; auto msg = calibration(); msg.r[1] = 0.5;
  state.observe(msg, policy(), "optical"); EXPECT_FALSE(state.check().usable);
}
TEST(StaticTree, RequiresCompleteTopologyAndAcceptsPersistentStaticData)
{
  h::StaticTree tree({{"sensor", "base"}}); EXPECT_FALSE(tree.check().usable);
  tree.observe(tf(), "publisher-1"); EXPECT_TRUE(tree.check().usable);
  auto again = tf(); again.transforms[0].header.stamp.sec = 100;
  tree.observe(again, "publisher-1"); EXPECT_TRUE(tree.check().usable);
}
TEST(StaticTree, RejectsCompetingAuthoritiesEvenForIdenticalValues)
{
  h::StaticTree tree({{"sensor", "base"}}); tree.observe(tf(), "publisher-1");
  tree.observe(tf(), "publisher-2"); EXPECT_EQ(tree.check().reason, "tf_multiple_authorities");
}
TEST(StaticTree, RejectsChangedStaticTransformAndUnknownEdges)
{
  h::StaticTree tree({{"sensor", "base"}}); tree.observe(tf(), "publisher-1");
  auto msg = tf(); msg.transforms[0].transform.translation.x = 1;
  tree.observe(msg, "publisher-1"); EXPECT_FALSE(tree.check().usable);
  h::StaticTree other({{"sensor", "base"}}); msg = tf(); msg.transforms[0].child_frame_id = "odom";
  other.observe(msg, "publisher-1"); EXPECT_FALSE(other.check().usable);
}
TEST(StaticTree, RejectsNonfiniteTransformAndCycles)
{
  h::StaticTree tree({{"sensor", "base"}}); auto msg = tf();
  msg.transforms[0].transform.rotation.w = std::nan(""); tree.observe(msg, "publisher-1");
  EXPECT_FALSE(tree.check().usable);
  const std::map<std::string, std::string> cycle{{"a", "b"}, {"b", "a"}};
  EXPECT_THROW(h::StaticTree{cycle}, std::invalid_argument);
}
