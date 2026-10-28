#include "dgbot_sensors/health.hpp"

#include <chrono>
#include <functional>
#include <memory>
#include <stdexcept>
#include <string>
#include <vector>

#include "diagnostic_msgs/msg/diagnostic_array.hpp"
#include "diagnostic_msgs/msg/diagnostic_status.hpp"
#include "diagnostic_msgs/msg/key_value.hpp"
#include "rclcpp/rclcpp.hpp"
#include "std_srvs/srv/trigger.hpp"

namespace dgbot_sensors
{
// Passive offline instrument, not a sensor driver or physical readiness gate.
// It publishes only diagnostics and never repairs/relabels incoming measurements.
class SensorsHealthMonitor : public rclcpp::Node
{
public:
  SensorsHealthMonitor() : Node("sensors_health_monitor")
  {
    mode_ = parameter<std::string>("source_mode", "");
    const auto calibration = parameter<std::string>("calibration_id", "");
    const std::string expected = mode_ == "fixture" ? "/sensors/offline" : "/sensors/replay";
    if ((mode_ != "fixture" && mode_ != "replay") || calibration != "synthetic-v1" ||
      get_namespace() != expected || get_parameter("use_sim_time").as_bool() != (mode_ == "replay"))
    {throw std::invalid_argument("Explicit offline mode/namespace/clock/synthetic calibration required; physical unsupported");}
    policy_.max_age = parameter<double>("max_acquisition_age", 0.0);
    policy_.max_gap = parameter<double>("max_arrival_gap", 0.0);
    policy_.future_tolerance = parameter<double>("future_tolerance", 0.0);
    policy_.min_rate = parameter<double>("min_rate_hz", 0.0);
    policy_.max_rate = parameter<double>("max_rate_hz", 0.0);
    policy_.scan_coverage = parameter<double>("min_scan_coverage", 0.0);
    policy_.depth_coverage = parameter<double>("min_depth_coverage", 0.0);
    policy_.depth_min = parameter<double>("depth_min_m", 0.0);
    policy_.depth_max = parameter<double>("depth_max_m", 0.0);
    policy_.scan_samples = positive_size("scan_samples");
    policy_.width = positive_size("image_width");
    policy_.height = positive_size("image_height");
    policy_.max_bytes = positive_size("max_image_bytes");
    policy_.color_encoding = parameter<std::string>("color_encoding", "");
    policy_.depth_encoding = parameter<std::string>("depth_encoding", "");
    health::validate(policy_);
    for (int i = 0; i < 4; ++i) {streams_.emplace_back(policy_);}
    tree_ = std::make_unique<health::StaticTree>(std::map<std::string, std::string>{
      {"fixture_laser", "fixture_base"}, {"fixture_imu", "fixture_base"},
      {"fixture_camera", "fixture_base"}, {"fixture_color_optical", "fixture_camera"},
      {"fixture_depth_optical", "fixture_camera"}});
    // Reject clock mutation even in direct component tests. Other declared
    // policy parameters are read-only for the complete observation session.
    parameter_guard_ = add_on_set_parameters_callback([this](const std::vector<rclcpp::Parameter> & values) {
        rcl_interfaces::msg::SetParametersResult result; result.successful = true;
        for (const auto & value : values) {
          if (value.get_name() == "use_sim_time" && value.as_bool() != (mode_ == "replay")) {
            result.successful = false; result.reason = "Offline clock policy is immutable";
          }
        }
        return result;
      });
    const auto qos = rclcpp::SensorDataQoS();
    subscriptions_.push_back(create_subscription<sensor_msgs::msg::LaserScan>("scan", qos,
      [this](sensor_msgs::msg::LaserScan::ConstSharedPtr msg, const rclcpp::MessageInfo & info) {
        // The header is the FIRST ray, not the publication/end-of-scan stamp.
        record(0, msg->header, "fixture_laser", health::scan(*msg, policy_), info,
          msg->ranges.empty() ? 0 : (msg->ranges.size()-1)*static_cast<double>(msg->time_increment));
      }));
    subscriptions_.push_back(create_subscription<sensor_msgs::msg::Imu>("imu/data", qos,
      [this](sensor_msgs::msg::Imu::ConstSharedPtr msg, const rclcpp::MessageInfo & info) {
        record(1, msg->header, "fixture_imu", health::imu(*msg), info);
      }));
    for (const bool depth : {false, true}) {
      const std::string prefix = depth ? "camera/depth/" : "camera/color/";
      const std::string frame = depth ? "fixture_depth_optical" : "fixture_color_optical";
      subscriptions_.push_back(create_subscription<sensor_msgs::msg::CameraInfo>(prefix+"camera_info", qos,
        [this, depth, frame](sensor_msgs::msg::CameraInfo::ConstSharedPtr msg, const rclcpp::MessageInfo & info) {
          if (identity(4+depth, info)) {calibrations_[depth].observe(*msg, policy_, frame);}
        }));
      subscriptions_.push_back(create_subscription<sensor_msgs::msg::Image>(
        prefix+(depth ? "image_rect_raw" : "image_raw"), qos,
        [this, depth, frame](sensor_msgs::msg::Image::ConstSharedPtr msg, const rclcpp::MessageInfo & info) {
          const auto result = calibrations_[depth].check().usable ? health::image(*msg, policy_, depth) :
            calibrations_[depth].check();
          record(depth ? 3 : 2, msg->header, frame, result, info);
        }));
    }
    subscriptions_.push_back(create_subscription<tf2_msgs::msg::TFMessage>(
      "tf_static", rclcpp::QoS(1).reliable().transient_local(),
      [this](tf2_msgs::msg::TFMessage::ConstSharedPtr msg, const rclcpp::MessageInfo & info) {
        const auto & gid = info.get_rmw_message_info().publisher_gid;
        tree_->observe(*msg, std::string(reinterpret_cast<const char *>(gid.data), sizeof(gid.data)));
      }));
    status_ = create_publisher<diagnostic_msgs::msg::DiagnosticArray>("status", 10);
    service_ = create_service<std_srvs::srv::Trigger>("health", [this](
        const std_srvs::srv::Trigger::Request::SharedPtr, std_srvs::srv::Trigger::Response::SharedPtr response) {
        const auto report = diagnostics();
        response->success = true;
        response->message = "offline_measurements_usable; physical_release=false";
        for (const auto & component : report.status) {
          if (component.level != diagnostic_msgs::msg::DiagnosticStatus::OK) {
            response->success = false;
            response->message = component.name+": "+component.message+"; physical_release=false";
            break;
          }
        }
      });
    timer_ = create_wall_timer(std::chrono::milliseconds(100), [this]() {status_->publish(diagnostics());});
  }

private:
  template<class T> T parameter(const std::string & name, const T & value)
  {
    rcl_interfaces::msg::ParameterDescriptor descriptor; descriptor.read_only = true;
    return declare_parameter<T>(name, value, descriptor);
  }
  std::size_t positive_size(const std::string & name)
  {
    const auto value = parameter<std::int64_t>(name, 0);
    if (value <= 0) {throw std::invalid_argument("Missing positive size: "+name);}
    return static_cast<std::size_t>(value);
  }
  static double steady()
  {return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count();}
  bool identity(std::size_t index, const rclcpp::MessageInfo & info)
  {
    const auto & gid = info.get_rmw_message_info().publisher_gid;
    const std::string owner(reinterpret_cast<const char *>(gid.data), sizeof(gid.data));
    if (owners_[index].empty()) {owners_[index] = owner;}
    else if (owners_[index] != owner) {competing_[index] = true;}
    return !competing_[index];
  }
  void record(std::size_t index, const std_msgs::msg::Header & header,
    const std::string & frame, const health::Result & content, const rclcpp::MessageInfo & info,
    double window = 0)
  {
    // Malformed nanoseconds must not be silently normalized into a valid time.
    const auto stamp = header.stamp.nanosec < 1000000000U ?
      static_cast<std::int64_t>(header.stamp.sec)*1000000000LL+header.stamp.nanosec : 0;
    const auto checked = identity(index, info) ? content :
      health::Result{false, "multiple_publishers_restart_required"};
    streams_[index].observe(stamp, now().seconds(), steady(), header.frame_id == frame, checked, window);
  }
  static void value(diagnostic_msgs::msg::DiagnosticStatus & status,
    const std::string & key, const std::string & text)
  {
    diagnostic_msgs::msg::KeyValue item; item.key = key; item.value = text;
    status.values.push_back(std::move(item));
  }
  diagnostic_msgs::msg::DiagnosticArray diagnostics() const
  {
    diagnostic_msgs::msg::DiagnosticArray report; report.header.stamp = now();
    const auto time = now().seconds(), wall = steady();
    const std::array<const char *, 7> names = {{"scan", "imu", "color", "depth",
      "color_calibration", "depth_calibration", "tf"}};
    for (std::size_t i = 0; i < names.size(); ++i) {
      const auto state = i < 6 && competing_[i] ? health::Result{false, "multiple_publishers_restart_required"} :
        (i < 4 ? streams_[i].check(time, wall) : (i < 6 ? calibrations_[i-4].check() : tree_->check()));
      diagnostic_msgs::msg::DiagnosticStatus status;
      status.name = std::string("dgbot_sensors/")+names[i]; status.hardware_id = "synthetic-v1";
      status.level = state.usable ? diagnostic_msgs::msg::DiagnosticStatus::OK :
        diagnostic_msgs::msg::DiagnosticStatus::ERROR;
      status.message = state.reason;
      value(status, "source_mode", mode_); value(status, "physical_release", "false");
      value(status, "usable", state.usable ? "true" : "false");
      if (i < 4) {
        const auto & stream = streams_[i];
        value(status, "data_observed", stream.observed() ? "true" : "false");
        value(status, "acquisition_age_s", std::to_string(stream.age(time)));
        value(status, "arrival_gap_s", std::to_string(stream.gap(wall)));
        value(status, "rate_hz", std::to_string(stream.rate()));
        value(status, "received", std::to_string(stream.received()));
        value(status, "rejected", std::to_string(stream.rejected()));
      }
      report.status.push_back(std::move(status));
    }
    return report;
  }
  std::string mode_;
  health::Policy policy_;
  std::vector<health::Stream> streams_;
  std::array<health::Calibration, 2> calibrations_;
  std::array<std::string, 6> owners_;
  std::array<bool, 6> competing_{};
  std::unique_ptr<health::StaticTree> tree_;
  rclcpp::node_interfaces::OnSetParametersCallbackHandle::SharedPtr parameter_guard_;
  std::vector<rclcpp::SubscriptionBase::SharedPtr> subscriptions_;
  rclcpp::Publisher<diagnostic_msgs::msg::DiagnosticArray>::SharedPtr status_;
  rclcpp::Service<std_srvs::srv::Trigger>::SharedPtr service_;
  rclcpp::TimerBase::SharedPtr timer_;
};
}  // namespace dgbot_sensors

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  int result = 0;
  try {rclcpp::spin(std::make_shared<dgbot_sensors::SensorsHealthMonitor>());}
  catch (const std::exception & error) {
    RCLCPP_ERROR(rclcpp::get_logger("sensors_health_monitor"), "%s", error.what()); result = 2;
  }
  rclcpp::shutdown();
  return result;
}
