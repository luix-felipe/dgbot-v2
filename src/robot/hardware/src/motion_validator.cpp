#include "dgbot_hardware/motion_validator.hpp"
#include "dgbot_hardware/motion_expectations.hpp"

#include <algorithm>
#include <cmath>
#include <functional>
#include <memory>
#include <stdexcept>
#include <utility>

namespace dgbot_hardware
{

namespace
{
constexpr std::array<const char *, 4> kWheelNames = {
  "front_left_wheel_joint",
  "front_right_wheel_joint",
  "rear_left_wheel_joint",
  "rear_right_wheel_joint"
};
}  // namespace

MotionValidator::MotionValidator()
: Node("motion_validator"),
  phase_started_(0, 0, get_clock()->get_clock_type()),
  boot_started_(std::chrono::steady_clock::now())
{
  const auto command_topic = declare_parameter<std::string>(
    "command_topic", "cmd_vel/test");
  const auto odometry_topic = declare_parameter<std::string>(
    "odometry_topic", "odom/raw");
  const auto joint_states_topic = declare_parameter<std::string>(
    "joint_states_topic", "joint_states");
  const auto ground_truth_topic = declare_parameter<std::string>(
    "ground_truth_topic", "");
  backend_ = declare_parameter<std::string>("backend", "monitor");
  command_frame_id_ = declare_parameter<std::string>("command_frame_id", "base_footprint");
  base_frame_id_ = declare_parameter<std::string>("base_frame_id", "base_footprint");
  odom_frame_id_ = declare_parameter<std::string>("odom_frame_id", "odom");
  run_validation_ = declare_parameter<bool>("run_validation", false);
  const auto include_diagonals = declare_parameter<bool>("include_diagonals", false);
  const auto include_combined = declare_parameter<bool>("include_combined", false);
  // The launch obtains this from controllers.yaml; never guess CAD geometry
  // when validating combined wheel signs.
  const auto projection = declare_parameter<double>("kinematic_projection", 0.0);
  if (include_combined && (!std::isfinite(projection) || projection <= 0.0)) {
    throw std::invalid_argument("Combined motion requires controller kinematic_projection");
  }

  const auto control_rate_hz = declare_parameter<double>("control_rate_hz", 20.0);
  data_timeout_ = declare_parameter<double>("data_timeout", data_timeout_);
  motion_duration_ = declare_parameter<double>("motion_duration", motion_duration_);
  settle_duration_ = declare_parameter<double>("settle_duration", settle_duration_);
  repeat_count_ = declare_parameter<int>("repeat_count", repeat_count_);
  linear_speed_ = declare_parameter<double>("linear_speed", linear_speed_);
  angular_speed_ = declare_parameter<double>("angular_speed", angular_speed_);
  max_linear_error_ = declare_parameter<double>("max_linear_error", max_linear_error_);
  max_angular_error_ = declare_parameter<double>("max_angular_error", max_angular_error_);
  max_cross_translation_ = declare_parameter<double>(
    "max_cross_translation", max_cross_translation_);
  max_cross_rotation_ = declare_parameter<double>(
    "max_cross_rotation", max_cross_rotation_);
  max_odom_position_error_ = declare_parameter<double>(
    "max_odom_position_error", max_odom_position_error_);
  max_odom_yaw_error_ = declare_parameter<double>(
    "max_odom_yaw_error", max_odom_yaw_error_);
  max_stop_time_ = declare_parameter<double>("max_stop_time", max_stop_time_);
  max_repeat_translation_spread_ = declare_parameter<double>(
    "max_repeat_translation_spread", max_repeat_translation_spread_);
  max_repeat_rotation_spread_ = declare_parameter<double>(
    "max_repeat_rotation_spread", max_repeat_rotation_spread_);
  stopped_joint_velocity_ = declare_parameter<double>(
    "stopped_joint_velocity", stopped_joint_velocity_);
  stopped_linear_velocity_ = declare_parameter<double>(
    "stopped_linear_velocity", stopped_linear_velocity_);
  stopped_angular_velocity_ = declare_parameter<double>(
    "stopped_angular_velocity", stopped_angular_velocity_);

  if (control_rate_hz <= 0.0 || data_timeout_ <= 0.0 || motion_duration_ <= 0.0 ||
    settle_duration_ < 0.0 || repeat_count_ < 1 || linear_speed_ <= 0.0 ||
    angular_speed_ <= 0.0 || max_stop_time_ <= 0.0)
  {
    throw std::invalid_argument("Motion validation parameters must be positive");
  }

  cases_ = {
    {"forward", linear_speed_, 0.0, 0.0, PrimaryAxis::X, {1, 1, 1, 1}},
    {"reverse", -linear_speed_, 0.0, 0.0, PrimaryAxis::X, {-1, -1, -1, -1}},
    {"left", 0.0, linear_speed_, 0.0, PrimaryAxis::Y, {-1, 1, 1, -1}},
    {"right", 0.0, -linear_speed_, 0.0, PrimaryAxis::Y, {1, -1, -1, 1}},
    {"counter_clockwise", 0.0, 0.0, angular_speed_, PrimaryAxis::YAW, {-1, 1, -1, 1}},
    {"clockwise", 0.0, 0.0, -angular_speed_, PrimaryAxis::YAW, {1, -1, 1, -1}}
  };
  // On a 45-degree diagonal, the opposite wheel pair intentionally receives zero.
  if (include_diagonals) {
    cases_.push_back({
      "diagonal_left", linear_speed_, linear_speed_, 0.0,
      PrimaryAxis::DIAGONAL, {0, 1, 1, 0}});
    cases_.push_back({
      "diagonal_right", linear_speed_, -linear_speed_, 0.0,
      PrimaryAxis::DIAGONAL, {1, 0, 0, 1}});
  }
  if (include_combined) {
    const auto add_combined = [&](const char * name, double vx, double vy, double wz) {
        cases_.push_back({name, vx, vy, wz, PrimaryAxis::COMBINED,
          expected_mecanum_signs(vx, vy, wz, projection)});
      };
    add_combined("combined_forward", linear_speed_, linear_speed_ / 2.0, angular_speed_);
    add_combined("combined_reverse", -linear_speed_, -linear_speed_ / 2.0, -angular_speed_);
    add_combined("combined_lateral", 0.0, linear_speed_, -angular_speed_);
  }

  command_publisher_ = create_publisher<geometry_msgs::msg::TwistStamped>(
    command_topic, rclcpp::QoS(10).reliable());
  odometry_subscription_ = create_subscription<nav_msgs::msg::Odometry>(
    odometry_topic, rclcpp::QoS(10).reliable(),
    std::bind(&MotionValidator::odometry_callback, this, std::placeholders::_1));
  joint_state_subscription_ = create_subscription<sensor_msgs::msg::JointState>(
    joint_states_topic, rclcpp::QoS(10).reliable(),
    std::bind(&MotionValidator::joint_state_callback, this, std::placeholders::_1));
  tf_subscription_ = create_subscription<tf2_msgs::msg::TFMessage>(
    "/tf", rclcpp::QoS(100).reliable(),
    std::bind(&MotionValidator::tf_callback, this, std::placeholders::_1));

  use_ground_truth_ = !ground_truth_topic.empty();
  if (use_ground_truth_) {
    ground_truth_subscription_ = create_subscription<nav_msgs::msg::Odometry>(
      ground_truth_topic, rclcpp::QoS(10).reliable(),
      std::bind(&MotionValidator::ground_truth_callback, this, std::placeholders::_1));
  }

  const auto control_period = std::chrono::duration<double>(1.0 / control_rate_hz);
  control_timer_ = create_wall_timer(
    std::chrono::duration_cast<std::chrono::nanoseconds>(control_period),
    std::bind(&MotionValidator::control_cycle, this));

  RCLCPP_INFO(
    get_logger(), "Motion validator initialized: backend=%s, validation=%s",
    backend_.c_str(), run_validation_ ? "enabled" : "safe monitor");
}

int MotionValidator::exit_code() const
{
  return exit_code_;
}

void MotionValidator::odometry_callback(const nav_msgs::msg::Odometry::SharedPtr message)
{
  latest_odometry_ = *message;
  received_odometry_ = true;
  if (!use_ground_truth_) {
    latest_ground_truth_ = *message;
    received_ground_truth_ = true;
  }
}

void MotionValidator::ground_truth_callback(
  const nav_msgs::msg::Odometry::SharedPtr message)
{
  latest_ground_truth_ = *message;
  received_ground_truth_ = true;
}

void MotionValidator::joint_state_callback(
  const sensor_msgs::msg::JointState::SharedPtr message)
{
  latest_joint_states_ = *message;
  received_joint_states_ = true;

  if (phase_ != Phase::MOVING) {
    return;
  }

  bool complete_sample = true;
  for (std::size_t wheel = 0; wheel < kWheelNames.size(); ++wheel) {
    const auto item = std::find(message->name.begin(), message->name.end(), kWheelNames[wheel]);
    if (item == message->name.end()) {
      complete_sample = false;
      break;
    }
    const auto index = static_cast<std::size_t>(std::distance(message->name.begin(), item));
    if (index >= message->velocity.size()) {
      complete_sample = false;
      break;
    }
    wheel_velocity_sums_[wheel] += message->velocity[index];
    wheel_velocity_abs_sums_[wheel] += std::abs(message->velocity[index]);
  }
  if (complete_sample) {
    ++wheel_samples_;
  }
}

void MotionValidator::tf_callback(const tf2_msgs::msg::TFMessage::SharedPtr message)
{
  for (const auto & transform : message->transforms) {
    if (transform.header.frame_id == odom_frame_id_ &&
      transform.child_frame_id == base_frame_id_)
    {
      received_odom_tf_ = true;
    }
  }
}

void MotionValidator::control_cycle()
{
  if (phase_ == Phase::COMPLETE) {
    publish_stop();
    if (++completion_cycles_ >= 5) {
      rclcpp::shutdown();
    }
    return;
  }

  if (phase_ == Phase::WAITING) {
    publish_stop();
    if (!data_ready()) {
      const auto waiting = std::chrono::duration<double>(
        std::chrono::steady_clock::now() - boot_started_).count();
      if (run_validation_ && waiting > data_timeout_) {
        fail_immediately("Timeout waiting for odometry, joint states, ground truth or odom TF");
      } else {
        RCLCPP_WARN_THROTTLE(
          get_logger(), *get_clock(), 2000,
          "Waiting for odometry, joint states, ground truth and odom TF");
      }
      return;
    }

    if (!run_validation_) {
      if (!monitor_ready_logged_) {
        RCLCPP_INFO(get_logger(), "Inputs ready; safe monitor continues publishing zero");
        monitor_ready_logged_ = true;
      }
      return;
    }

    if (latest_odometry_.header.frame_id != odom_frame_id_ ||
      latest_odometry_.child_frame_id != base_frame_id_)
    {
      fail_immediately("Odometry frame contract is invalid");
      return;
    }

    RCLCPP_INFO(
      get_logger(), "Starting %zu cases x %d repetitions",
      cases_.size(), repeat_count_);
    phase_ = Phase::SETTLING;
    phase_started_ = now();
    return;
  }

  const double phase_elapsed = (now() - phase_started_).seconds();
  if (phase_ == Phase::SETTLING) {
    publish_stop();
    if (phase_elapsed >= settle_duration_ && robot_stopped()) {
      begin_case();
    } else if (phase_elapsed > settle_duration_ + max_stop_time_) {
      fail_immediately("Robot did not settle before starting the next measurement");
    }
    return;
  }

  const auto & motion_case = cases_[case_index_];
  if (phase_ == Phase::MOVING) {
    if (phase_elapsed >= motion_duration_) {
      publish_stop();
      phase_ = Phase::STOPPING;
      phase_started_ = now();
    } else {
      publish_command(
        motion_case.linear_x, motion_case.linear_y, motion_case.angular_z);
    }
    return;
  }

  publish_stop();
  if (robot_stopped()) {
    finish_case(phase_elapsed);
  } else if (phase_elapsed > max_stop_time_) {
    check(false, motion_case.name + ": robot did not stop within limit");
    finish_case(phase_elapsed);
  }
}

void MotionValidator::begin_case()
{
  start_odometry_pose_ = pose_from_odometry(latest_odometry_);
  start_ground_truth_pose_ = pose_from_odometry(latest_ground_truth_);
  wheel_velocity_sums_.fill(0.0);
  wheel_velocity_abs_sums_.fill(0.0);
  wheel_samples_ = 0;
  phase_ = Phase::MOVING;
  phase_started_ = now();

  const auto & motion_case = cases_[case_index_];
  // Start the command and the measurement together, not one timer tick apart.
  publish_command(motion_case.linear_x, motion_case.linear_y, motion_case.angular_z);
  RCLCPP_INFO(
    get_logger(), "RUN %s repetition %d/%d: vx=%.3f vy=%.3f wz=%.3f",
    motion_case.name.c_str(), repeat_index_ + 1, repeat_count_,
    motion_case.linear_x, motion_case.linear_y, motion_case.angular_z);
}

void MotionValidator::finish_case(double stop_time)
{
  const auto & motion_case = cases_[case_index_];
  const auto odom_delta = relative_delta(
    start_odometry_pose_, pose_from_odometry(latest_odometry_));
  const auto truth_delta = relative_delta(
    start_ground_truth_pose_, pose_from_odometry(latest_ground_truth_));

  double actual_primary = 0.0;
  double expected_primary = 0.0;
  double primary_limit = max_linear_error_;
  double cross_translation = 0.0;
  double cross_rotation = std::abs(truth_delta.yaw);
  bool passed = true;

  if (motion_case.primary_axis == PrimaryAxis::X) {
    actual_primary = truth_delta.x;
    expected_primary = motion_case.linear_x * motion_duration_;
    cross_translation = std::abs(truth_delta.y);
  } else if (motion_case.primary_axis == PrimaryAxis::Y) {
    actual_primary = truth_delta.y;
    expected_primary = motion_case.linear_y * motion_duration_;
    cross_translation = std::abs(truth_delta.x);
  } else if (motion_case.primary_axis == PrimaryAxis::DIAGONAL) {
    const double speed = std::hypot(motion_case.linear_x, motion_case.linear_y);
    actual_primary =
      (truth_delta.x * motion_case.linear_x + truth_delta.y * motion_case.linear_y) / speed;
    expected_primary = speed * motion_duration_;
    cross_translation = std::abs(
      truth_delta.x * motion_case.linear_y - truth_delta.y * motion_case.linear_x) / speed;
  } else if (motion_case.primary_axis == PrimaryAxis::COMBINED) {
    const auto expected = expected_planar_motion(
      motion_case.linear_x, motion_case.linear_y, motion_case.angular_z, motion_duration_);
    actual_primary = std::hypot(truth_delta.x, truth_delta.y);
    expected_primary = std::hypot(expected[0], expected[1]);
    // Vector error also catches wrong direction with the right path length.
    cross_translation = std::hypot(truth_delta.x - expected[0], truth_delta.y - expected[1]);
    cross_rotation = std::abs(normalize_angle(truth_delta.yaw - expected[2]));
    passed &= check(cross_translation <= max_linear_error_, motion_case.name + ": combined endpoint");
    passed &= check(cross_rotation <= max_angular_error_, motion_case.name + ": combined yaw");
    primary_measurements_[motion_case.name + "_yaw"].push_back(truth_delta.yaw);
  } else {
    actual_primary = truth_delta.yaw;
    expected_primary = motion_case.angular_z * motion_duration_;
    primary_limit = max_angular_error_;
    cross_translation = std::hypot(truth_delta.x, truth_delta.y);
    cross_rotation = 0.0;
  }

  const double odom_position_error = std::hypot(
    odom_delta.x - truth_delta.x, odom_delta.y - truth_delta.y);
  const double odom_yaw_error = std::abs(normalize_angle(
    odom_delta.yaw - truth_delta.yaw));

  passed &= check(
    std::abs(actual_primary - expected_primary) <= primary_limit,
    motion_case.name + ": primary motion error");
  passed &= check(
    cross_translation <= max_cross_translation_,
    motion_case.name + ": cross-axis translation");
  passed &= check(
    cross_rotation <= max_cross_rotation_,
    motion_case.name + ": cross-axis rotation");
  passed &= check(
    odom_position_error <= max_odom_position_error_,
    motion_case.name + ": odometry position error");
  passed &= check(
    odom_yaw_error <= max_odom_yaw_error_,
    motion_case.name + ": odometry yaw error");
  passed &= check(
    stop_time <= max_stop_time_,
    motion_case.name + ": stop time");
  passed &= check(
    wheel_signs_match(motion_case),
    motion_case.name + ": wheel signs");

  primary_measurements_[motion_case.name].push_back(actual_primary);
  RCLCPP_INFO(
    get_logger(), "%s %s: expected=%.4f actual=%.4f cross_m=%.4f "
    "cross_rad=%.4f odom_m=%.4f odom_rad=%.4f stop=%.3f",
    passed ? "PASS" : "FAIL", motion_case.name.c_str(),
    expected_primary, actual_primary, cross_translation, cross_rotation,
    odom_position_error, odom_yaw_error, stop_time);

  ++case_index_;
  if (case_index_ >= cases_.size()) {
    case_index_ = 0;
    ++repeat_index_;
  }

  if (repeat_index_ >= repeat_count_) {
    finish_validation();
  } else {
    phase_ = Phase::SETTLING;
    phase_started_ = now();
  }
}

void MotionValidator::finish_validation()
{
  for (const auto & motion_case : cases_) {
    const auto & values = primary_measurements_.at(motion_case.name);
    const auto limits = std::minmax_element(values.begin(), values.end());
    const double spread = *limits.second - *limits.first;
    const double allowed = motion_case.primary_axis == PrimaryAxis::YAW ?
      max_repeat_rotation_spread_ : max_repeat_translation_spread_;
    check(spread <= allowed, motion_case.name + ": repeatability spread");
    if (motion_case.primary_axis == PrimaryAxis::COMBINED) {
      const auto & yaws = primary_measurements_.at(motion_case.name + "_yaw");
      const auto range = std::minmax_element(yaws.begin(), yaws.end());
      check(*range.second - *range.first <= max_repeat_rotation_spread_,
        motion_case.name + ": yaw repeatability spread");
    }
  }

  exit_code_ = failures_.empty() ? 0 : 1;
  if (failures_.empty()) {
    RCLCPP_INFO(get_logger(), "VALIDATION PASS: all motion criteria passed");
  } else {
    RCLCPP_ERROR(
      get_logger(), "VALIDATION FAIL: %zu criteria failed", failures_.size());
    for (const auto & failure : failures_) {
      RCLCPP_ERROR(get_logger(), "  - %s", failure.c_str());
    }
  }
  phase_ = Phase::COMPLETE;
  completion_cycles_ = 0;
}

void MotionValidator::fail_immediately(const std::string & reason)
{
  failures_.push_back(reason);
  exit_code_ = 1;
  RCLCPP_ERROR(get_logger(), "VALIDATION FAIL: %s", reason.c_str());
  phase_ = Phase::COMPLETE;
  completion_cycles_ = 0;
}

void MotionValidator::publish_command(
  double linear_x, double linear_y, double angular_z)
{
  const auto stamp = now();
  // Simulated time is zero until Gazebo publishes /clock. Sending an unstamped
  // command before that point only creates a controller warning.
  if (stamp.nanoseconds() == 0) {
    return;
  }

  geometry_msgs::msg::TwistStamped command;
  command.header.stamp = stamp;
  command.header.frame_id = command_frame_id_;
  command.twist.linear.x = linear_x;
  command.twist.linear.y = linear_y;
  command.twist.angular.z = angular_z;
  command_publisher_->publish(command);
}

void MotionValidator::publish_stop()
{
  publish_command(0.0, 0.0, 0.0);
}

bool MotionValidator::data_ready() const
{
  return received_odometry_ && received_ground_truth_ &&
         received_joint_states_ && received_odom_tf_;
}

bool MotionValidator::robot_stopped() const
{
  const auto & twist = latest_odometry_.twist.twist;
  if (std::hypot(twist.linear.x, twist.linear.y) > stopped_linear_velocity_ ||
    std::abs(twist.angular.z) > stopped_angular_velocity_)
  {
    return false;
  }

  // Stationary hubs do not imply a stationary Mecanum chassis: passive rollers
  // can still slide. Ground truth must also settle before recording a result.
  const auto & truth_twist = latest_ground_truth_.twist.twist;
  if (std::hypot(truth_twist.linear.x, truth_twist.linear.y) > stopped_linear_velocity_ ||
    std::abs(truth_twist.angular.z) > stopped_angular_velocity_)
  {
    return false;
  }

  for (const auto * wheel_name : kWheelNames) {
    const auto item = std::find(
      latest_joint_states_.name.begin(), latest_joint_states_.name.end(), wheel_name);
    if (item == latest_joint_states_.name.end()) {
      return false;
    }
    const auto index = static_cast<std::size_t>(
      std::distance(latest_joint_states_.name.begin(), item));
    if (index >= latest_joint_states_.velocity.size() ||
      std::abs(latest_joint_states_.velocity[index]) > stopped_joint_velocity_)
    {
      return false;
    }
  }
  return true;
}

bool MotionValidator::wheel_signs_match(const MotionCase & motion_case) const
{
  if (wheel_samples_ < 3) {
    return false;
  }
  for (std::size_t index = 0; index < wheel_velocity_sums_.size(); ++index) {
    const double mean = wheel_velocity_sums_[index] / static_cast<double>(wheel_samples_);
    if (motion_case.expected_wheel_signs[index] == 0) {
      const double mean_absolute =
        wheel_velocity_abs_sums_[index] / static_cast<double>(wheel_samples_);
      if (mean_absolute > stopped_joint_velocity_) {
        return false;
      }
      continue;
    }
    if (mean * static_cast<double>(motion_case.expected_wheel_signs[index]) <= 0.05) {
      return false;
    }
  }
  return true;
}

bool MotionValidator::check(bool condition, const std::string & description)
{
  if (!condition) {
    failures_.push_back(description);
  }
  return condition;
}

MotionValidator::PlanarPose MotionValidator::pose_from_odometry(
  const nav_msgs::msg::Odometry & message)
{
  const auto & position = message.pose.pose.position;
  const auto & q = message.pose.pose.orientation;
  const double sin_yaw = 2.0 * (q.w * q.z + q.x * q.y);
  const double cos_yaw = 1.0 - 2.0 * (q.y * q.y + q.z * q.z);
  return {position.x, position.y, std::atan2(sin_yaw, cos_yaw)};
}

MotionValidator::PlanarDelta MotionValidator::relative_delta(
  const PlanarPose & start, const PlanarPose & finish)
{
  const double world_x = finish.x - start.x;
  const double world_y = finish.y - start.y;
  const double cosine = std::cos(start.yaw);
  const double sine = std::sin(start.yaw);
  return {
    cosine * world_x + sine * world_y,
    -sine * world_x + cosine * world_y,
    normalize_angle(finish.yaw - start.yaw)
  };
}

double MotionValidator::normalize_angle(double angle)
{
  return std::atan2(std::sin(angle), std::cos(angle));
}

}  // namespace dgbot_hardware

int main(int argc, char * argv[])
{
  rclcpp::init(argc, argv);
  auto node = std::make_shared<dgbot_hardware::MotionValidator>();
  rclcpp::spin(node);
  const int exit_code = node->exit_code();
  if (rclcpp::ok()) {
    rclcpp::shutdown();
  }
  return exit_code;
}
