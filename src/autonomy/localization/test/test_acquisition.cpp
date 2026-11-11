#include "dgbot_localization/acquisition.hpp"
#include <gtest/gtest.h>

using dgbot_localization::Acquisition;
TEST(Acquisition, RequiresExplicitFiniteDeadlines)
{
  EXPECT_THROW(Acquisition(0, 1, 0.1), std::invalid_argument);
  EXPECT_THROW(Acquisition(1, NAN, 0.1), std::invalid_argument);
  EXPECT_THROW(Acquisition(1, 1, -1), std::invalid_argument);
}
TEST(Acquisition, StartsUnknown)
{Acquisition stream(1, 0.5, 0.05); EXPECT_EQ(stream.problem(1000000000, 1), "waiting_for_measurement");}
TEST(Acquisition, AcceptsAdvancingData)
{
  Acquisition stream(1, 0.5, 0.05); stream.observe(1000000000, 1000000000, 1, true);
  EXPECT_TRUE(stream.problem(1100000000, 1.1).empty()); EXPECT_EQ(stream.count(), 1U);
}
TEST(Acquisition, RepeatedStampCannotRefreshArrival)
{
  Acquisition stream(1, 0.5, 0.05); stream.observe(1000000000, 1000000000, 1, true);
  stream.observe(1000000000, 1100000000, 1.1, true);
  EXPECT_EQ(stream.problem(1100000000, 1.1), "acquisition_not_advancing");
  EXPECT_EQ(stream.arrival(), 1); EXPECT_EQ(stream.count(), 1U);
}
TEST(Acquisition, RegressionCannotResetEpochSilently)
{
  Acquisition stream(1, 0.5, 0.05); stream.observe(2000000000, 2000000000, 1, true);
  stream.observe(1000000000, 1000000000, 1.1, true);
  EXPECT_EQ(stream.problem(1000000000, 1.1), "acquisition_not_advancing");
  EXPECT_EQ(stream.stamp(), 2000000000);
}
TEST(Acquisition, InvalidContentDoesNotRenewData)
{
  Acquisition stream(1, 0.5, 0.05); stream.observe(1000000000, 1000000000, 1, true);
  stream.observe(1100000000, 1100000000, 1.1, false);
  EXPECT_EQ(stream.problem(1100000000, 1.1), "invalid_measurement"); EXPECT_EQ(stream.arrival(), 1);
}
TEST(Acquisition, RejectsStaleFutureAndZeroStamps)
{
  Acquisition stream(1, 0.5, 0.05);
  stream.observe(1, 2000000000, 1, true); EXPECT_EQ(stream.problem(2000000000, 1), "stale_acquisition");
  stream.observe(3000000000, 2000000000, 1, true); EXPECT_EQ(stream.problem(2000000000, 1), "future_acquisition");
  stream.observe(0, 2000000000, 1, true); EXPECT_EQ(stream.problem(2000000000, 1), "invalid_stamp_or_clock");
}
TEST(Acquisition, FrozenRosTimeStillExpiresByWallClock)
{
  Acquisition stream(1, 0.5, 0.05); stream.observe(1000000000, 1000000000, 1, true);
  EXPECT_EQ(stream.problem(1000000000, 1.6), "arrival_timeout");
}
TEST(Acquisition, ChecksClockJumpsAndAcquisitionAgeIndependently)
{
  Acquisition stream(1, 0.5, 0.05); stream.observe(2000000000, 2000000000, 1, true);
  EXPECT_EQ(stream.problem(1000000000, 1.1), "clock_regressed");
  EXPECT_EQ(stream.problem(4000000000, 1.1), "stale_acquisition");
}
TEST(Acquisition, NewAdvancingDataCanRecoverMeasurementButDoesNotArmAnything)
{
  Acquisition stream(1, 0.5, 0.05); stream.observe(1000000000, 1000000000, 1, true);
  stream.observe(1000000000, 1100000000, 1.1, true);
  stream.observe(1200000000, 1200000000, 1.2, true);
  EXPECT_TRUE(stream.problem(1200000000, 1.2).empty());
}
