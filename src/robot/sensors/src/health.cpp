#include "dgbot_sensors/health.hpp"

#include <algorithm>
#include <cmath>
#include <cstring>
#include <limits>
#include <stdexcept>

namespace dgbot_sensors::health
{
namespace
{
Result ok() {return {true, "usable"};}
Result bad(const std::string & reason) {return {false, reason};}
template<class Values> bool finite(const Values & values)
{
  return std::all_of(values.begin(), values.end(), [](double v) {return std::isfinite(v);});
}
bool vector_ok(const geometry_msgs::msg::Vector3 & v)
{return std::isfinite(v.x) && std::isfinite(v.y) && std::isfinite(v.z);}
bool covariance(const std::array<double, 9> & c)
{
  // All-zero means unknown, not perfect certainty. Required IMU components
  // must provide a finite, symmetric, positive-semidefinite covariance.
  if (!finite(c) || c[0] < 0 || c[4] < 0 || c[8] < 0 || c[0]+c[4]+c[8] <= 0) {
    return false;
  }
  constexpr double epsilon = 1e-12;
  if (std::abs(c[1]-c[3]) > epsilon || std::abs(c[2]-c[6]) > epsilon ||
    std::abs(c[5]-c[7]) > epsilon) {return false;}
  const auto determinant = c[0]*(c[4]*c[8]-c[5]*c[7]) -
    c[1]*(c[3]*c[8]-c[5]*c[6]) + c[2]*(c[3]*c[7]-c[4]*c[6]);
  return c[0]*c[4]-c[1]*c[3] >= -epsilon && c[0]*c[8]-c[2]*c[6] >= -epsilon &&
         c[4]*c[8]-c[5]*c[7] >= -epsilon && determinant >= -epsilon;
}
bool rotation(const geometry_msgs::msg::Quaternion & q)
{
  const auto norm = q.x*q.x + q.y*q.y + q.z*q.z + q.w*q.w;
  return std::isfinite(norm) && std::abs(norm-1.0) < 1e-6;
}
}  // namespace

void validate(const Policy & p)
{
  for (double value : {p.max_age, p.max_gap, p.future_tolerance, p.min_rate, p.max_rate,
    p.scan_coverage, p.depth_coverage, p.depth_min, p.depth_max})
  {if (!std::isfinite(value) || value <= 0) {throw std::invalid_argument("Invalid health policy");}}
  if (p.min_rate >= p.max_rate || p.scan_coverage > 1 || p.depth_coverage > 1 ||
    p.depth_min >= p.depth_max || p.scan_samples < 2 || p.scan_samples > 16384 ||
    !p.width || !p.height || p.width > 4096 || p.height > 4096 ||
    !p.max_bytes || p.max_bytes > 64*1024*1024 ||
    (p.color_encoding != "rgb8" && p.color_encoding != "bgr8" && p.color_encoding != "mono8") ||
    (p.depth_encoding != "16UC1" && p.depth_encoding != "32FC1"))
  {throw std::invalid_argument("Unsupported or unbounded health profile");}
}

Result scan(const sensor_msgs::msg::LaserScan & msg, const Policy & p)
{
  if (msg.ranges.size() != p.scan_samples ||
    (!msg.intensities.empty() && msg.intensities.size() != p.scan_samples))
  {return bad("scan_size");}
  for (double value : {msg.angle_min, msg.angle_max, msg.angle_increment,
    msg.time_increment, msg.scan_time, msg.range_min, msg.range_max})
  {if (!std::isfinite(value)) {return bad("scan_nonfinite_metadata");}}
  const double window = (msg.ranges.size()-1)*static_cast<double>(msg.time_increment);
  if (msg.angle_increment <= 0 || msg.angle_max <= msg.angle_min || msg.range_min < 0 ||
    msg.range_max <= msg.range_min || msg.scan_time <= 0 || msg.time_increment <= 0 ||
    window > msg.scan_time * 1.001 || std::abs(msg.angle_max-msg.angle_min -
    (msg.ranges.size()-1)*static_cast<double>(msg.angle_increment)) > 1e-5)
  {return bad("scan_geometry_or_timing");}
  std::size_t valid = 0;
  for (const float range : msg.ranges) {
    if (std::isnan(range)) {continue;}
    // REP-117: +/-Inf are meaningful conditions, never substitutes for packet loss.
    if (std::isinf(range) || (range >= msg.range_min && range <= msg.range_max)) {++valid;}
    else {return bad("scan_out_of_range");}
  }
  if (!finite(msg.intensities)) {return bad("scan_intensity");}
  return static_cast<double>(valid)/p.scan_samples >= p.scan_coverage ? ok() : bad("scan_coverage");
}

Result imu(const sensor_msgs::msg::Imu & msg)
{
  if (!vector_ok(msg.angular_velocity) || !vector_ok(msg.linear_acceleration) ||
    !covariance(msg.angular_velocity_covariance) || !covariance(msg.linear_acceleration_covariance))
  {return bad("imu_vector_or_covariance");}
  // An unavailable orientation is not a made-up identity/yaw observation.
  if (msg.orientation_covariance[0] != -1 &&
    (!rotation(msg.orientation) || !covariance(msg.orientation_covariance)))
  {return bad("imu_orientation");}
  return ok();
}

Result image(const sensor_msgs::msg::Image & msg, const Policy & p, bool depth)
{
  if (msg.width != p.width || msg.height != p.height ||
    msg.encoding != (depth ? p.depth_encoding : p.color_encoding) || msg.is_bigendian > 1)
  {return bad("image_profile");}
  const std::size_t bytes = depth ? (msg.encoding == "16UC1" ? 2 : 4) :
    (msg.encoding == "mono8" ? 1 : 3);
  const std::size_t size = static_cast<std::size_t>(msg.step)*msg.height;
  if (msg.step < p.width*bytes || size > p.max_bytes || msg.data.size() != size) {
    return bad("image_layout_or_size");
  }
  if (!depth) {return ok();}
  std::size_t valid = 0;
  for (std::size_t row = 0; row < p.height; ++row) {
    for (std::size_t col = 0; col < p.width; ++col) {
      const auto offset = row*msg.step + col*bytes;
      std::uint32_t bits = 0;
      for (std::size_t byte = 0; byte < bytes; ++byte) {
        const auto shift = msg.is_bigendian ? bytes-1-byte : byte;
        bits |= static_cast<std::uint32_t>(msg.data[offset+byte]) << (8*shift);
      }
      float meters;
      if (bytes == 2) {meters = static_cast<float>(bits)*0.001F;}  // REP-118 millimeters.
      else {std::memcpy(&meters, &bits, sizeof(meters));}
      if (std::isfinite(meters) && meters >= p.depth_min && meters <= p.depth_max) {++valid;}
    }
  }
  return static_cast<double>(valid)/(p.width*p.height) >= p.depth_coverage ? ok() : bad("depth_coverage");
}

void Stream::observe(std::int64_t stamp, double ros_now, double steady_now,
  bool frame_ok, const Result & content, double window)
{
  ++received_;
  latest_ = content;
  if (!frame_ok) {latest_ = bad("frame_mismatch");}
  else if (stamp <= 0 || !std::isfinite(ros_now) || ros_now <= 0 ||
    !std::isfinite(steady_now) || !std::isfinite(window) || window < 0)
  {latest_ = bad("invalid_clock_or_stamp");}
  else if (stamp <= stamp_) {latest_ = bad("stamp_repeated_or_regressed");}
  else if (ros_now-stamp*1e-9 < -policy_.future_tolerance ||
    ros_now-(stamp*1e-9+window) < -policy_.future_tolerance)
  {latest_ = bad("stamp_in_future");}
  else if (ros_now-stamp*1e-9 > policy_.max_age) {latest_ = bad("acquisition_stale");}
  if (!latest_.usable) {++rejected_; return;}
  if (accepted_ && steady_now <= arrived_) {
    latest_ = bad("arrival_clock_regressed"); ++rejected_; return;
  }
  rate_ = accepted_ ? 1.0/(steady_now-arrived_) : 0;
  stamp_ = stamp; arrived_ = steady_now; ++accepted_;
}
Result Stream::check(double ros_now, double steady_now) const
{
  if (!latest_.usable) {return latest_;}
  if (!std::isfinite(ros_now) || ros_now <= 0 || !std::isfinite(steady_now) || steady_now < arrived_) {
    return bad("invalid_clock");
  }
  if (age(ros_now) < -policy_.future_tolerance) {return bad("clock_regressed");}
  if (age(ros_now) > policy_.max_age) {return bad("acquisition_stale");}
  if (gap(steady_now) > policy_.max_gap) {return bad("arrival_timeout");}
  if (accepted_ < 2) {return bad("waiting_for_rate");}
  if (rate_ < policy_.min_rate || rate_ > policy_.max_rate) {return bad("rate_outside_profile");}
  return ok();
}
double Stream::age(double now) const
{return accepted_ ? now-stamp_*1e-9 : std::numeric_limits<double>::infinity();}
double Stream::gap(double now) const
{return accepted_ ? now-arrived_ : std::numeric_limits<double>::infinity();}

void Calibration::observe(const sensor_msgs::msg::CameraInfo & msg, const Policy & p,
  const std::string & frame)
{
  if (changed_) {return;}
  if (initialized_ && (msg.width != reference_.width || msg.height != reference_.height ||
    msg.distortion_model != reference_.distortion_model || msg.d != reference_.d || msg.k != reference_.k ||
    msg.r != reference_.r || msg.p != reference_.p || msg.roi != reference_.roi ||
    msg.binning_x != reference_.binning_x || msg.binning_y != reference_.binning_y))
  {changed_ = true; state_ = bad("calibration_changed_restart_required"); return;}
  if (msg.header.frame_id != frame || msg.width != p.width || msg.height != p.height ||
    msg.distortion_model != "plumb_bob" || msg.d.size() != 5 || !finite(msg.d) ||
    !finite(msg.k) || !finite(msg.r) || !finite(msg.p) || msg.k[0] <= 0 || msg.k[4] <= 0 ||
    msg.p[0] <= 0 || msg.p[5] <= 0 || msg.k[8] != 1 || msg.p[10] != 1 ||
    msg.k[2] < 0 || msg.k[2] >= p.width || msg.k[5] < 0 || msg.k[5] >= p.height ||
    msg.binning_x > 1 || msg.binning_y > 1 || msg.roi.width || msg.roi.height ||
    msg.roi.x_offset || msg.roi.y_offset)
  {state_ = bad("calibration_profile_or_intrinsics"); return;}
  const double determinant = msg.r[0]*(msg.r[4]*msg.r[8]-msg.r[5]*msg.r[7]) -
    msg.r[1]*(msg.r[3]*msg.r[8]-msg.r[5]*msg.r[6]) +
    msg.r[2]*(msg.r[3]*msg.r[7]-msg.r[4]*msg.r[6]);
  if (std::abs(determinant-1) > 1e-6) {state_ = bad("calibration_rotation"); return;}
  for (std::size_t row = 0; row < 3; ++row) {
    for (std::size_t other = 0; other < 3; ++other) {
      double dot = 0;
      for (std::size_t col = 0; col < 3; ++col) {dot += msg.r[row*3+col]*msg.r[other*3+col];}
      if (std::abs(dot-(row == other ? 1.0 : 0.0)) > 1e-6) {
        state_ = bad("calibration_rotation"); return;
      }
    }
  }
  reference_ = msg; initialized_ = true; state_ = ok();
}

StaticTree::StaticTree(std::map<std::string, std::string> edges) : expected_(std::move(edges))
{
  if (expected_.empty() || expected_.size() > 16) {throw std::invalid_argument("Invalid fixture tree");}
  for (const auto & [child, parent] : expected_) {
    std::string current = child;
    for (std::size_t depth = 0; expected_.count(current); ++depth) {
      if (depth >= expected_.size()) {throw std::invalid_argument("Cyclic fixture tree");}
      current = expected_.at(current);
    }
    if (child.empty() || parent.empty() || child == parent) {throw std::invalid_argument("Invalid TF edge");}
  }
}
void StaticTree::observe(const tf2_msgs::msg::TFMessage & msg, const std::string & authority)
{
  if (!fault_.empty()) {return;}
  if (authority.empty() || msg.transforms.size() > 16) {fault_ = "invalid_tf_batch"; return;}
  for (const auto & tf : msg.transforms) {
    const auto found = expected_.find(tf.child_frame_id);
    if (found == expected_.end() || found->second != tf.header.frame_id ||
      !vector_ok(tf.transform.translation) || !rotation(tf.transform.rotation))
    {fault_ = "tf_edge_or_transform"; return;}
    if (owners_.count(tf.child_frame_id) && owners_.at(tf.child_frame_id) != authority) {
      fault_ = "tf_multiple_authorities"; return;
    }
    if (transforms_.count(tf.child_frame_id) && transforms_.at(tf.child_frame_id) != tf.transform) {
      fault_ = "static_tf_changed_restart_required"; return;
    }
    owners_[tf.child_frame_id] = authority; transforms_[tf.child_frame_id] = tf.transform;
  }
}
Result StaticTree::check() const
{
  if (!fault_.empty()) {return bad(fault_);}
  return owners_.size() == expected_.size() ? ok() : bad("waiting_for_static_tf");
}
}  // namespace dgbot_sensors::health
