#include <cmath>
#include <limits>

#include "gtest/gtest.h"
#include "dgbot_hardware/motion_expectations.hpp"

using dgbot_hardware::expected_planar_motion;

TEST(MotionExpectations, TranslationAndRotationHaveAnalyticEndpoints)
{
  const auto straight = expected_planar_motion(0.1, -0.2, 0.0, 2.0);
  EXPECT_DOUBLE_EQ(straight[0], 0.2);
  EXPECT_DOUBLE_EQ(straight[1], -0.4);
  EXPECT_DOUBLE_EQ(straight[2], 0.0);
  const auto rotation = expected_planar_motion(0.0, 0.0, 0.5, 2.0);
  EXPECT_DOUBLE_EQ(rotation[0], 0.0);
  EXPECT_DOUBLE_EQ(rotation[1], 0.0);
  EXPECT_DOUBLE_EQ(rotation[2], 1.0);
}

TEST(MotionExpectations, CombinedTwistFollowsArcNotStraightLine)
{
  const double pi = std::acos(-1.0);
  const auto arc = expected_planar_motion(1.0, 0.5, 1.0, pi / 2.0);
  EXPECT_NEAR(arc[0], 0.5, 1e-12);
  EXPECT_NEAR(arc[1], 1.5, 1e-12);
  EXPECT_NEAR(arc[2], pi / 2.0, 1e-12);
}

TEST(MotionExpectations, NegativeRotationAndSmallAnglesRemainStable)
{
  const auto arc = expected_planar_motion(1.0, -0.5, -1.0, std::acos(-1.0) / 2.0);
  EXPECT_NEAR(arc[0], 0.5, 1e-12);
  EXPECT_NEAR(arc[1], -1.5, 1e-12);
  const auto small = expected_planar_motion(0.1, 0.2, 1e-12, 1.0);
  EXPECT_NEAR(small[0], 0.1, 1e-12);
  EXPECT_NEAR(small[1], 0.2, 1e-12);
}

TEST(MotionExpectations, InvalidInputIsRejected)
{
  EXPECT_THROW(expected_planar_motion(0.0, 0.0, 0.0, -1.0), std::invalid_argument);
  EXPECT_THROW(expected_planar_motion(std::numeric_limits<double>::quiet_NaN(), 0, 0, 1),
    std::invalid_argument);
}

TEST(MotionExpectations, CombinedWheelSignsRespectGeometryAndReversal)
{
  const auto signs = dgbot_hardware::expected_mecanum_signs(0.1, 0.05, 0.25, 0.500551);
  const auto reversed = dgbot_hardware::expected_mecanum_signs(-0.1, -0.05, -0.25, 0.500551);
  const std::array<int, 4> expected{-1, 1, 1, 1};
  EXPECT_EQ(signs, expected);
  for (std::size_t i = 0; i < signs.size(); ++i) {
    EXPECT_EQ(reversed[i], -signs[i]);
  }
  const auto diagonal = dgbot_hardware::expected_mecanum_signs(0.1, 0.1, 0.0, 0.500551);
  const std::array<int, 4> expected_diagonal{0, 1, 1, 0};
  EXPECT_EQ(diagonal, expected_diagonal);
}
