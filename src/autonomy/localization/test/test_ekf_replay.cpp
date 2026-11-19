// Original bounded synthetic fixtures, not a driver or replay of physical data.
// Link the BSD-3-Clause upstream EKF, do not copy its implementation. API/origin
// and the deliberately excluded ROS wrapper are documented in validation/localization.md.
#include <cmath>
#include <cstdint>
#include <stdexcept>
#include <string>
#include <vector>

#include <Eigen/Eigenvalues>
#include <gtest/gtest.h>
#include <rclcpp/parameter_map.hpp>
#include <robot_localization/ekf.hpp>
#include <robot_localization/filter_common.hpp>
#include "dgbot_localization/acquisition.hpp"

namespace
{
namespace rl = robot_localization;
using Params = std::vector<rclcpp::Parameter>;
constexpr std::int64_t epoch = 10000000000LL;
constexpr std::int64_t step = 20000000LL;  // 50 Hz fixture; no sleep/wall clock.
constexpr int samples = 100;              // Exactly two synthetic seconds.

Params load(const char * filename, const char * node)
{
  return rclcpp::parameter_map_from_yaml_file(filename).at(node);
}

const rclcpp::Parameter & param(const Params & params, const std::string & key)
{
  for (const auto & value : params) {
    if (value.get_name() == key) {return value;}
  }
  throw std::invalid_argument("Missing replay configuration parameter: " + key);
}

Eigen::MatrixXd diagonal(const std::vector<double> & values)
{
  if (values.size() != rl::STATE_SIZE) {throw std::invalid_argument("Expected 15 variances");}
  Eigen::MatrixXd result = Eigen::MatrixXd::Zero(rl::STATE_SIZE, rl::STATE_SIZE);
  for (int index = 0; index < rl::STATE_SIZE; ++index) {
    if (!std::isfinite(values[index]) || values[index] <= 0.0) {
      throw std::invalid_argument("Expected finite positive variance");
    }
    result(index, index) = values[index];
  }
  return result;
}

enum class Source {Wheels, Imu};

struct Replay
{
  Params config = load(DGBOT_EKF_CONFIG, "/ekf_filter_node");
  Params health = load(DGBOT_HEALTH_CONFIG, "/localization_health_monitor");
  rl::Ekf filter;
  dgbot_localization::Acquisition wheels{
    param(health, "max_message_age").as_double(), param(health, "max_wall_age").as_double(),
    param(health, "future_tolerance").as_double()};
  dgbot_localization::Acquisition imu{
    param(health, "max_message_age").as_double(), param(health, "max_wall_age").as_double(),
    param(health, "future_tolerance").as_double()};
  std::vector<Eigen::VectorXd> states;

  Replay()
  {
    if (!param(config, "two_d_mode").as_bool()) {
      throw std::invalid_argument("This fixture models planar measurements only");
    }
    filter.setProcessNoiseCovariance(diagonal(param(config, "process_noise_covariance").as_double_array()));
    filter.setEstimateErrorCovariance(diagonal(param(config, "initial_estimate_covariance").as_double_array()));
    filter.setSensorTimeout(rclcpp::Duration::from_seconds(param(config, "sensor_timeout").as_double()));
    // The core defaults to no control. Deliberately do not configure/set any
    // control vector: this tests measurements, not the simulated cmd_vel model.
    ::testing::Test::RecordProperty("scope", "synthetic_memory_no_dds");
    ::testing::Test::RecordProperty("physical_release", "false");
    ::testing::Test::RecordProperty("use_control_in_fixture", "false");
    ::testing::Test::RecordProperty("robot_localization_version", DGBOT_RL_VERSION);
  }

  rl::Measurement measurement(Source source, std::int64_t stamp, double vx, double vy,
    double wz, bool adversarial_unselected = false)
  {
    rl::Measurement result;
    result.time_ = rclcpp::Time(stamp, RCL_ROS_TIME);
    result.topic_name_ = source == Source::Wheels ? "synthetic_wheels" : "synthetic_imu";
    result.update_vector_ = param(config, source == Source::Wheels ? "odom0_config" : "imu0_config").as_bool_array();
    if (result.update_vector_.size() != rl::STATE_SIZE) {throw std::invalid_argument("Invalid fusion mask");}
    result.measurement_ = Eigen::VectorXd::Zero(rl::STATE_SIZE);
    result.covariance_ = Eigen::MatrixXd::Identity(rl::STATE_SIZE, rl::STATE_SIZE);
    if (source == Source::Wheels) {
      result.measurement_[rl::StateMemberVx] = vx;
      result.measurement_[rl::StateMemberVy] = vy;
      // Fixture-only variances matching the documented simulation baseline.
      result.covariance_(rl::StateMemberVx, rl::StateMemberVx) = 0.02;
      result.covariance_(rl::StateMemberVy, rl::StateMemberVy) = 0.08;
      if (adversarial_unselected) {
        result.measurement_[rl::StateMemberX] = 100.0;
        result.measurement_[rl::StateMemberY] = -100.0;
        result.measurement_[rl::StateMemberYaw] = 2.0;
        result.measurement_[rl::StateMemberVyaw] = -3.0;
      }
    } else {
      result.measurement_[rl::StateMemberVyaw] = wz;
      result.covariance_(rl::StateMemberVyaw, rl::StateMemberVyaw) = 0.001;
      if (adversarial_unselected) {
        result.measurement_[rl::StateMemberYaw] = -2.0;
        result.measurement_[rl::StateMemberAx] = 5.0;
        result.measurement_[rl::StateMemberAy] = -5.0;
      }
    }
    // Synthetic planar constraints only. The upstream RosFilter performs frame
    // transforms and two_d preprocessing; that ROS wrapper is NOT run here.
    for (int index : {rl::StateMemberZ, rl::StateMemberRoll, rl::StateMemberPitch,
        rl::StateMemberVz, rl::StateMemberVroll, rl::StateMemberVpitch, rl::StateMemberAz})
    {
      result.update_vector_[index] = true;
      result.measurement_[index] = 0.0;
      result.covariance_(index, index) = 1e-6;
    }
    return result;
  }

  void observe(Source source, std::int64_t stamp, std::int64_t now, double wall,
    double vx = 0.1, double vy = 0.0, double wz = 0.0, bool adversarial = false)
  {
    auto & watchdog = source == Source::Wheels ? wheels : imu;
    watchdog.observe(stamp, now, wall, true);
    // Keep the monitor independent: it NEVER gates/filters inputs to the EKF
    // in production. Even repeated stamps are passed to the core in this test.
    filter.processMeasurement(measurement(source, stamp, vx, vy, wz, adversarial));
    states.push_back(filter.getState());
  }

  void paired(int index, double vx = 0.1, double vy = 0.0, double wz = 0.0,
    bool adversarial = false)
  {
    const auto time = epoch + index * step;
    observe(Source::Wheels, time, time, index * 0.02, vx, vy, wz, adversarial);
    observe(Source::Imu, time, time, index * 0.02, vx, vy, wz, adversarial);
  }

  void run(double vx, double vy, double wz, bool adversarial = false)
  {
    for (int index = 0; index <= samples; ++index) {paired(index, vx, vy, wz, adversarial);}
  }
};

void finite_psd(Replay & replay)
{
  EXPECT_TRUE(replay.filter.getState().allFinite());
  const auto & covariance = replay.filter.getEstimateErrorCovariance();
  ASSERT_TRUE(covariance.allFinite());
  EXPECT_LT((covariance - covariance.transpose()).cwiseAbs().maxCoeff(), 1e-10);
  Eigen::SelfAdjointEigenSolver<Eigen::MatrixXd> solver(covariance);
  ASSERT_EQ(solver.info(), Eigen::Success);
  EXPECT_GE(solver.eigenvalues().minCoeff(), -1e-10);
}

struct Motion {const char * name; double vx; double vy; double wz;};
class HolonomicReplay : public ::testing::TestWithParam<Motion> {};

TEST_P(HolonomicReplay, MatchesAnalyticalBodyVelocityWithoutControl)
{
  Replay replay;
  const auto motion = GetParam();
  replay.run(motion.vx, motion.vy, motion.wz);
  const double duration = samples * step * 1e-9;
  double x = motion.vx * duration, y = motion.vy * duration;
  const double yaw = motion.wz * duration;
  if (motion.wz != 0.0) {
    x = (motion.vx * std::sin(yaw) + motion.vy * (std::cos(yaw) - 1.0)) / motion.wz;
    y = (motion.vx * (1.0 - std::cos(yaw)) + motion.vy * std::sin(yaw)) / motion.wz;
  }
  const auto & state = replay.filter.getState();
  const double error = std::hypot(state[rl::StateMemberX] - x, state[rl::StateMemberY] - y);
  EXPECT_LT(error, 0.005);  // Declared synthetic numerical oracle, not physical accuracy.
  EXPECT_NEAR(state[rl::StateMemberYaw], yaw, 0.01);
  EXPECT_NEAR(state[rl::StateMemberVx], motion.vx, 0.005);
  EXPECT_NEAR(state[rl::StateMemberVy], motion.vy, 0.005);
  EXPECT_NEAR(state[rl::StateMemberVyaw], motion.wz, 0.005);
  EXPECT_TRUE(replay.wheels.problem(epoch + samples * step, 2.0).empty());
  EXPECT_TRUE(replay.imu.problem(epoch + samples * step, 2.0).empty());
  EXPECT_EQ(replay.states.size(), 202U);
  finite_psd(replay);
  RecordProperty("position_error_m", std::to_string(error));
  RecordProperty("yaw_error_rad", std::to_string(std::abs(state[rl::StateMemberYaw] - yaw)));
}

INSTANTIATE_TEST_SUITE_P(Synthetic, HolonomicReplay, ::testing::Values(
    Motion{"forward", 0.1, 0.0, 0.0}, Motion{"reverse", -0.1, 0.0, 0.0},
    Motion{"left", 0.0, 0.1, 0.0}, Motion{"right", 0.0, -0.1, 0.0},
    Motion{"ccw", 0.0, 0.0, 0.25}, Motion{"cw", 0.0, 0.0, -0.25},
    Motion{"diagonal", 0.1, 0.1, 0.0}, Motion{"reverse_diagonal", -0.1, -0.1, 0.0},
    Motion{"arc", 0.1, 0.05, 0.25}),
  [](const auto & info) {return info.param.name;});

TEST(EkfReplay, LoadsExistingMasksMatricesAndWatchdogsWithoutEditingThem)
{
  Replay replay;
  std::vector<bool> wheels(rl::STATE_SIZE, false), imu(rl::STATE_SIZE, false);
  wheels[rl::StateMemberVx] = wheels[rl::StateMemberVy] = true;
  imu[rl::StateMemberVyaw] = true;
  EXPECT_EQ(param(replay.config, "odom0_config").as_bool_array(), wheels);
  EXPECT_EQ(param(replay.config, "imu0_config").as_bool_array(), imu);
  EXPECT_TRUE(param(replay.config, "use_control").as_bool());  // Production unchanged.
  EXPECT_TRUE(replay.filter.getProcessNoiseCovariance().isApprox(
      diagonal(param(replay.config, "process_noise_covariance").as_double_array()), 1e-14));
  EXPECT_TRUE(replay.filter.getEstimateErrorCovariance().isApprox(
      diagonal(param(replay.config, "initial_estimate_covariance").as_double_array()), 1e-14));
  EXPECT_DOUBLE_EQ(replay.filter.getSensorTimeout().seconds(),
    param(replay.config, "sensor_timeout").as_double());
  // No measurement was replayed yet. Do not read the unused control buffer:
  // this core API does not guarantee its contents before setControl().
  EXPECT_FALSE(replay.filter.getInitializedStatus());
}

TEST(EkfReplay, RepeatedMemoryReplayHasIdenticalTraceWithinNumericalTolerance)
{
  Replay first, second;
  first.run(0.1, -0.05, 0.25);
  second.run(0.1, -0.05, 0.25);
  ASSERT_EQ(first.states.size(), second.states.size());
  for (std::size_t index = 0; index < first.states.size(); ++index) {
    EXPECT_LT((first.states[index] - second.states[index]).norm(), 1e-12) << index;
  }
  EXPECT_TRUE(first.filter.getEstimateErrorCovariance().isApprox(
      second.filter.getEstimateErrorCovariance(), 1e-12));
}

TEST(EkfReplay, WheelYawAndAbsoluteImuYawCannotContaminateSelectedFusion)
{
  Replay reference, adversarial;
  reference.run(0.1, 0.05, 0.25);
  adversarial.run(0.1, 0.05, 0.25, true);
  ASSERT_EQ(reference.states.size(), adversarial.states.size());
  for (std::size_t index = 0; index < reference.states.size(); ++index) {
    EXPECT_LT((reference.states[index] - adversarial.states[index]).norm(), 1e-12) << index;
  }
}

TEST(EkfReplay, FreshWheelUpdatesDoNotRenewFrozenImuAcquisition)
{
  Replay replay;
  replay.paired(0);
  const auto accepted = replay.imu.count();
  for (int index = 1; index <= samples; ++index) {
    const auto now = epoch + index * step;
    replay.observe(Source::Wheels, now, now, index * 0.02);
    replay.observe(Source::Imu, epoch, now, index * 0.02);
    EXPECT_EQ(replay.imu.count(), accepted);
  }
  EXPECT_EQ(replay.imu.problem(epoch + samples * step, 2.0), "acquisition_not_advancing");
  EXPECT_GT(replay.filter.getState()[rl::StateMemberX], 0.1);
  finite_psd(replay);
  replay.paired(samples + 1);
  EXPECT_TRUE(replay.imu.problem(epoch + (samples + 1) * step, 2.02).empty());
}

TEST(EkfReplay, ImuDropoutDoesNotBecomeHealthyBecauseFilterStillProducesEstimates)
{
  Replay replay;
  replay.paired(0);
  const double before = replay.filter.getEstimateErrorCovariance()(rl::StateMemberVyaw, rl::StateMemberVyaw);
  for (int index = 1; index <= samples; ++index) {
    const auto now = epoch + index * step;
    replay.observe(Source::Wheels, now, now, index * 0.02);
  }
  EXPECT_EQ(replay.imu.problem(epoch + samples * step, 2.0), "stale_acquisition");
  EXPECT_GT(replay.filter.getEstimateErrorCovariance()(rl::StateMemberVyaw, rl::StateMemberVyaw), before);
  EXPECT_TRUE(replay.wheels.problem(epoch + samples * step, 2.0).empty());
  EXPECT_EQ(replay.imu.count(), 1U);
  finite_psd(replay);
}

TEST(EkfReplay, WheelDropoutLeavesTranslationUnobservedEvenWithNewImuData)
{
  Replay replay;
  replay.paired(0);
  const double before = replay.filter.getEstimateErrorCovariance()(rl::StateMemberVx, rl::StateMemberVx);
  for (int index = 1; index <= samples; ++index) {
    const auto now = epoch + index * step;
    replay.observe(Source::Imu, now, now, index * 0.02);
  }
  EXPECT_EQ(replay.wheels.problem(epoch + samples * step, 2.0), "stale_acquisition");
  EXPECT_GT(replay.filter.getEstimateErrorCovariance()(rl::StateMemberVx, rl::StateMemberVx), before);
  EXPECT_TRUE(replay.imu.problem(epoch + samples * step, 2.0).empty());
  EXPECT_EQ(replay.wheels.count(), 1U);
  finite_psd(replay);
}

TEST(EkfReplay, PredictionWithoutMeasurementsGrowsUncertaintyAndDoesNotRenewAcquisition)
{
  Replay replay;
  replay.paired(0);
  const auto before = replay.filter.getEstimateErrorCovariance().eval();
  replay.filter.predict(rclcpp::Time(epoch + 2 * 1000000000LL, RCL_ROS_TIME),
    rclcpp::Duration::from_seconds(2.0));
  const auto & after = replay.filter.getEstimateErrorCovariance();
  EXPECT_GT(after(rl::StateMemberX, rl::StateMemberX), before(rl::StateMemberX, rl::StateMemberX));
  EXPECT_GT(after(rl::StateMemberVx, rl::StateMemberVx), before(rl::StateMemberVx, rl::StateMemberVx));
  EXPECT_EQ(replay.wheels.count(), 1U);
  EXPECT_EQ(replay.imu.count(), 1U);
  EXPECT_EQ(replay.wheels.problem(epoch + 2 * 1000000000LL, 2.0), "stale_acquisition");
  EXPECT_EQ(replay.imu.problem(epoch + 2 * 1000000000LL, 2.0), "stale_acquisition");
  finite_psd(replay);
}

TEST(EkfReplay, FrozenRosClockExpiresByIndependentSyntheticSteadyTime)
{
  Replay replay;
  replay.paired(0);
  const auto state = replay.filter.getState().eval();
  const double expired = param(replay.health, "max_wall_age").as_double() + 0.01;
  EXPECT_EQ(replay.wheels.problem(epoch, expired), "arrival_timeout");
  EXPECT_EQ(replay.imu.problem(epoch, expired), "arrival_timeout");
  EXPECT_DOUBLE_EQ((replay.filter.getState() - state).norm(), 0.0);
}
}  // namespace
