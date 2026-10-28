#pragma once

#include <array>
#include <cstddef>
#include <cstdint>
#include <map>
#include <string>

#include "sensor_msgs/msg/camera_info.hpp"
#include "sensor_msgs/msg/image.hpp"
#include "sensor_msgs/msg/imu.hpp"
#include "sensor_msgs/msg/laser_scan.hpp"
#include "tf2_msgs/msg/tf_message.hpp"

namespace dgbot_sensors::health
{
// Only a synthetic acceptance policy, never a device's approved physical limits.
struct Policy
{
  double max_age{}, max_gap{}, future_tolerance{}, min_rate{}, max_rate{};
  double scan_coverage{}, depth_coverage{}, depth_min{}, depth_max{};
  std::size_t scan_samples{}, width{}, height{}, max_bytes{};
  std::string color_encoding, depth_encoding;
};
void validate(const Policy &);
struct Result
{
  bool usable{};
  std::string reason;
};
Result scan(const sensor_msgs::msg::LaserScan &, const Policy &);
Result imu(const sensor_msgs::msg::Imu &);
Result image(const sensor_msgs::msg::Image &, const Policy &, bool depth);

// A copied stamp or callback cannot refresh the last usable measurement.
// Arrival uses monotonic seconds; acquisition uses the explicitly selected ROS clock.
class Stream
{
public:
  explicit Stream(Policy policy) : policy_(policy) {validate(policy_);}
  void observe(std::int64_t stamp, double ros_now, double steady_now,
    bool frame_ok, const Result & content, double acquisition_window = 0.0);
  Result check(double ros_now, double steady_now) const;
  bool observed() const {return received_ != 0;}
  double age(double ros_now) const;
  double gap(double steady_now) const;
  double rate() const {return rate_;}
  std::uint64_t received() const {return received_;}
  std::uint64_t rejected() const {return rejected_;}
private:
  Policy policy_;
  Result latest_{false, "waiting_for_measurement"};
  std::int64_t stamp_{};
  double arrived_{}, rate_{};
  std::uint64_t received_{}, rejected_{}, accepted_{};
};

// CameraInfo is session-persistent, not a measurement freshness heartbeat.
class Calibration
{
public:
  void observe(const sensor_msgs::msg::CameraInfo &, const Policy &, const std::string & frame);
  const Result & check() const {return state_;}
private:
  Result state_{false, "waiting_for_calibration"};
  sensor_msgs::msg::CameraInfo reference_;
  bool initialized_{}, changed_{};
};

// Fixed fixture topology only. No robot TF, inferred mounting or dynamic transforms.
class StaticTree
{
public:
  explicit StaticTree(std::map<std::string, std::string> child_parent);
  void observe(const tf2_msgs::msg::TFMessage &, const std::string & authority);
  Result check() const;
private:
  std::map<std::string, std::string> expected_, owners_;
  std::map<std::string, geometry_msgs::msg::Transform> transforms_;
  std::string fault_;
};
}  // namespace dgbot_sensors::health
