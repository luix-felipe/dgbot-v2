#ifndef DGBOT_HARDWARE__MOTION_VALIDATOR_HPP_
#define DGBOT_HARDWARE__MOTION_VALIDATOR_HPP_

#include <array>
#include <chrono>
#include <map>
#include <string>
#include <vector>

#include "geometry_msgs/msg/twist_stamped.hpp"
#include "nav_msgs/msg/odometry.hpp"
#include "rclcpp/rclcpp.hpp"
#include "sensor_msgs/msg/joint_state.hpp"
#include "tf2_msgs/msg/tf_message.hpp"

namespace dgbot_hardware
{

class MotionValidator : public rclcpp::Node
{
public:
  explicit MotionValidator();

  int exit_code() const;

private:
  enum class Phase {WAITING, SETTLING, MOVING, STOPPING, COMPLETE};
  enum class PrimaryAxis {X, Y, YAW, DIAGONAL, COMBINED};

  struct PlanarPose
  {
    double x{0.0};
    double y{0.0};
    double yaw{0.0};
  };

  struct PlanarDelta
  {
    double x{0.0};
    double y{0.0};
    double yaw{0.0};
  };

  struct MotionCase
  {
    std::string name;
    double linear_x;
    double linear_y;
    double angular_z;
    PrimaryAxis primary_axis;
    std::array<int, 4> expected_wheel_signs;
  };

  void odometry_callback(const nav_msgs::msg::Odometry::SharedPtr message);
  void ground_truth_callback(const nav_msgs::msg::Odometry::SharedPtr message);
  void joint_state_callback(const sensor_msgs::msg::JointState::SharedPtr message);
  void tf_callback(const tf2_msgs::msg::TFMessage::SharedPtr message);

  void control_cycle();
  void begin_case();
  void finish_case(double stop_time);
  void finish_validation();
  void fail_immediately(const std::string & reason);
  void publish_command(double linear_x, double linear_y, double angular_z);
  void publish_stop();

  bool data_ready() const;
  bool robot_stopped() const;
  bool wheel_signs_match(const MotionCase & motion_case) const;
  bool check(bool condition, const std::string & description);

  static PlanarPose pose_from_odometry(const nav_msgs::msg::Odometry & message);
  static PlanarDelta relative_delta(
    const PlanarPose & start, const PlanarPose & finish);
  static double normalize_angle(double angle);

  rclcpp::Publisher<geometry_msgs::msg::TwistStamped>::SharedPtr command_publisher_;
  rclcpp::Subscription<nav_msgs::msg::Odometry>::SharedPtr odometry_subscription_;
  rclcpp::Subscription<nav_msgs::msg::Odometry>::SharedPtr ground_truth_subscription_;
  rclcpp::Subscription<sensor_msgs::msg::JointState>::SharedPtr joint_state_subscription_;
  rclcpp::Subscription<tf2_msgs::msg::TFMessage>::SharedPtr tf_subscription_;
  rclcpp::TimerBase::SharedPtr control_timer_;

  std::string backend_;
  std::string command_frame_id_;
  std::string base_frame_id_;
  std::string odom_frame_id_;
  bool run_validation_{false};
  bool use_ground_truth_{false};

  double data_timeout_{10.0};
  double motion_duration_{1.0};
  double settle_duration_{0.4};
  int repeat_count_{2};
  double linear_speed_{0.1};
  double angular_speed_{0.25};
  double max_linear_error_{0.03};
  double max_angular_error_{0.08};
  double max_cross_translation_{0.04};
  double max_cross_rotation_{0.08};
  double max_odom_position_error_{0.04};
  double max_odom_yaw_error_{0.08};
  double max_stop_time_{0.5};
  double max_repeat_translation_spread_{0.02};
  double max_repeat_rotation_spread_{0.04};
  double stopped_joint_velocity_{0.1};
  double stopped_linear_velocity_{0.02};
  double stopped_angular_velocity_{0.03};

  bool received_odometry_{false};
  bool received_ground_truth_{false};
  bool received_joint_states_{false};
  bool received_odom_tf_{false};
  bool monitor_ready_logged_{false};

  nav_msgs::msg::Odometry latest_odometry_;
  nav_msgs::msg::Odometry latest_ground_truth_;
  sensor_msgs::msg::JointState latest_joint_states_;
  PlanarPose start_odometry_pose_;
  PlanarPose start_ground_truth_pose_;

  std::vector<MotionCase> cases_;
  std::size_t case_index_{0};
  int repeat_index_{0};
  Phase phase_{Phase::WAITING};
  rclcpp::Time phase_started_;
  std::chrono::steady_clock::time_point boot_started_;
  std::array<double, 4> wheel_velocity_sums_{{0.0, 0.0, 0.0, 0.0}};
  std::array<double, 4> wheel_velocity_abs_sums_{{0.0, 0.0, 0.0, 0.0}};
  std::size_t wheel_samples_{0};
  std::map<std::string, std::vector<double>> primary_measurements_;
  std::vector<std::string> failures_;
  int exit_code_{0};
  int completion_cycles_{0};
};

}  // namespace dgbot_hardware

#endif  // DGBOT_HARDWARE__MOTION_VALIDATOR_HPP_
