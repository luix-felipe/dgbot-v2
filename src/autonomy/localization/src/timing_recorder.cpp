#include <algorithm>
#include <chrono>
#include <cmath>
#include <iostream>
#include <map>
#include <memory>
#include <string>
#include <vector>

#include "dgbot_localization/timing_trace.hpp"
#include "diagnostic_msgs/msg/diagnostic_array.hpp"
#include "nav_msgs/msg/odometry.hpp"
#include "rclcpp/rclcpp.hpp"
#include "rosgraph_msgs/msg/clock.hpp"
#include "sensor_msgs/msg/imu.hpp"
#include "sensor_msgs/msg/laser_scan.hpp"
#include "std_msgs/msg/bool.hpp"
#include "tf2_msgs/msg/tf_message.hpp"

namespace dgbot_localization
{
namespace
{
std::int64_t steady()
{return std::chrono::duration_cast<std::chrono::nanoseconds>(std::chrono::steady_clock::now().time_since_epoch()).count();}
rclcpp::NodeOptions passive_options()
{
  return rclcpp::NodeOptions().enable_rosout(false).start_parameter_services(false).
         start_parameter_event_publisher(false).use_clock_thread(false).
         parameter_overrides({rclcpp::Parameter("start_type_description_service", false)});
}
}  // namespace

// Subscription-only instrument. Never publishes health, TF, readiness or commands,
// calls services, or changes existing validity/deadlines. Arrival is observer-local.
class TimingRecorder : public rclcpp::Node
{
public:
  TimingRecorder() : Node("timing_recorder", passive_options()), born_(steady()), tick_(born_)
  {
    const auto mode = parameter<std::string>("source_mode", "");
    duration_ = parameter<double>("duration_s", 1800.0);
    const auto path = parameter<std::string>("output_file", "");
    const auto records = parameter<std::int64_t>("max_records", 1000000);
    const auto bytes = parameter<std::int64_t>("max_bytes", 67108864);
    if ((mode != "fixture" && mode != "sim") || get_parameter("use_sim_time").as_bool() ||
      !std::isfinite(duration_) || duration_ < 0.05 || duration_ > 1800 || records < 32 || bytes < 16384)
    {throw std::invalid_argument("Recorder requires explicit fixture/sim mode, wall timer and finite bounds");}
    writer_ = std::make_unique<trace::Writer>(path, records, bytes);
    const auto system_ns = std::chrono::duration_cast<std::chrono::nanoseconds>(
      std::chrono::system_clock::now().time_since_epoch()).count();
    writer_->append("\"event\":\"start\",\"schema\":1,\"source_mode\":"+trace::quote(mode)+
      ",\"physical_release\":false,\"steady_origin_ns\":"+std::to_string(born_)+
      ",\"system_origin_ns\":"+std::to_string(system_ns)+",\"duration_s\":"+std::to_string(duration_)+
      ",\"max_records\":"+std::to_string(records)+",\"max_bytes\":"+std::to_string(bytes));
    odom_frame_ = parameter<std::string>("odom_frame", "odom");
    base_frame_ = parameter<std::string>("base_frame", "base_footprint");
    map_frame_ = parameter<std::string>("map_frame", "map");
    subscribe<rosgraph_msgs::msg::Clock>("clock", "/clock", rclcpp::ClockQoS(),
      [this](const auto & msg) {
        const auto value = trace::stamp(msg.clock.sec, msg.clock.nanosec);
        const auto previous = histories_["clock"].last_stamp;
        if (value && previous && *value < *previous) {++epoch_;}
        clock_ = value;
        sample("clock", msg.clock);
      });
    subscribe<nav_msgs::msg::Odometry>("wheel_odometry", "/odom/raw", rclcpp::SensorDataQoS(),
      [this](const auto & msg) {sample("wheel_odometry", msg.header.stamp);});
    subscribe<sensor_msgs::msg::Imu>("imu", "/imu/data", rclcpp::SensorDataQoS(),
      [this](const auto & msg) {sample("imu", msg.header.stamp);});
    subscribe<nav_msgs::msg::Odometry>("ekf_output", "/odometry/filtered", rclcpp::SensorDataQoS(),
      [this](const auto & msg) {sample("ekf_output", msg.header.stamp);});
    subscribe<sensor_msgs::msg::LaserScan>("scan", "/scan/slam", rclcpp::SensorDataQoS(),
      [this](const auto & msg) {sample("scan", msg.header.stamp);});
    subscribe<tf2_msgs::msg::TFMessage>("tf", "/tf", rclcpp::SensorDataQoS(),
      [this](const auto & msg) {
        // Ignore high-rate wheel/sensor transforms, and bound malformed batches.
        if (msg.transforms.size() > 128) {
          event("\"event\":\"input_truncated\",\"stream\":\"tf\",\"ignored_entries\":"+
            std::to_string(msg.transforms.size()-128));
        }
        for (std::size_t i = 0; i < std::min<std::size_t>(msg.transforms.size(), 128); ++i) {
          const auto & t = msg.transforms[i];
          if (t.header.frame_id == odom_frame_ && t.child_frame_id == base_frame_) {sample("tf_local", t.header.stamp);}
          if (t.header.frame_id == map_frame_ && t.child_frame_id == odom_frame_) {sample("tf_global", t.header.stamp);}
        }
      });
    for (const auto & stream : {"localization_healthy", "navigation_ready", "system_ready"}) {
      const std::map<std::string, std::string> topics = {
        {"localization_healthy", "/localization/healthy"},
        {"navigation_ready", "/navigation/ready"}, {"system_ready", "/system/ready"}};
      subscribe<std_msgs::msg::Bool>(stream, topics.at(stream), rclcpp::QoS(1).reliable().transient_local(),
        [this, stream](const auto & msg) {
          event("\"event\":\"readiness\",\"stream\":"+trace::quote(stream)+
            ",\"value\":"+(msg.data ? "true" : "false")+",\"headerless\":true,\"retained_possible\":true");
        });
    }
    for (const auto & stream : {"diagnostics", "system_diagnostics"}) {
      subscribe<diagnostic_msgs::msg::DiagnosticArray>(stream,
        std::string(stream) == "diagnostics" ? "/diagnostics" : "/system/diagnostics", rclcpp::SensorDataQoS(),
        [this, stream](const auto & msg) {diagnostics(stream, msg);});
    }
    timer_ = create_wall_timer(std::chrono::milliseconds(100), [this]() {
        const auto wall = steady();
        const auto & clock = histories_["clock"];
        event("\"event\":\"tick\",\"observer_gap_ns\":"+std::to_string(wall-tick_)+
          ",\"clock_arrival_age_ns\":"+trace::number(clock.arrival ? std::optional<std::int64_t>(wall-*clock.arrival) : std::nullopt)+
          ",\"clock_progress_age_ns\":"+trace::number(clock.progress ? std::optional<std::int64_t>(wall-*clock.progress) : std::nullopt));
        tick_ = wall;
        if ((wall-born_)*1e-9 >= duration_) {finish("duration_elapsed"); rclcpp::shutdown();}
      });
    event("\"event\":\"observer_ready\"");
  }
  void finish(const std::string & reason)
  {if (writer_ && !writer_->closed()) {writer_->finish(reason);}}
  int result() const {return limited_ ? 3 : 0;}
private:
  template<typename T> T parameter(const std::string & name, const T & initial)
  {
    rcl_interfaces::msg::ParameterDescriptor descriptor; descriptor.read_only = true;
    return declare_parameter<T>(name, initial, descriptor);
  }
  template<typename Message, typename Callback>
  void subscribe(const std::string & stream, const std::string & fallback,
    const rclcpp::QoS & qos, Callback callback)
  {
    const auto topic = parameter<std::string>(stream+"_topic", fallback);
    if (topic.size() > 256) {throw std::invalid_argument("Recorder topic name exceeds trace bound");}
    auto subscription = create_subscription<Message>(topic, qos,
      [callback](typename Message::ConstSharedPtr msg) {callback(*msg);});
    event("\"event\":\"subscription\",\"stream\":"+trace::quote(stream)+
      ",\"topic\":"+trace::quote(subscription->get_topic_name()));
    subscriptions_.push_back(subscription);
  }
  void event(const std::string & fields)
  {
    const auto system_ns = std::chrono::duration_cast<std::chrono::nanoseconds>(
      std::chrono::system_clock::now().time_since_epoch()).count();
    if (!writer_->append(fields+",\"arrival_steady_ns\":"+std::to_string(steady())+
      ",\"arrival_system_ns\":"+std::to_string(system_ns)+
      ",\"clock_ns\":"+trace::number(clock_)+",\"clock_epoch\":"+std::to_string(epoch_)))
    {limited_ = true; rclcpp::shutdown();}
  }
  void sample(const std::string & stream, const builtin_interfaces::msg::Time & stamp)
  {
    const auto ns = trace::stamp(stamp.sec, stamp.nanosec);
    event("\"event\":\"sample\",\"stream\":"+trace::quote(stream)+",\"stamp_ns\":"+
      trace::number(ns)+",\"stamp_age_ns\":"+
      trace::number(clock_ && ns ? std::optional<std::int64_t>(*clock_-*ns) : std::nullopt)+
      histories_[stream].observe(ns, steady()));
  }
  void diagnostics(const std::string & stream, const diagnostic_msgs::msg::DiagnosticArray & msg)
  {
    if (msg.status.size() > 32) {
      event("\"event\":\"input_truncated\",\"stream\":"+trace::quote(stream)+
        ",\"ignored_entries\":"+std::to_string(msg.status.size()-32));
    }
    for (std::size_t i = 0; i < std::min<std::size_t>(msg.status.size(), 32); ++i) {
      const auto & s = msg.status[i];
      if (s.name.rfind("dgbot_localization/", 0) != 0 && s.name.rfind("dgbot_bringup/", 0) != 0 &&
        s.name.rfind("dgbot_navigation/", 0) != 0) {continue;}
      std::string values = "[";
      bool text_truncated = s.name.size() > 128 || s.message.size() > 256;
      // Preserve bounded diagnostic context, never image/range/pose payloads.
      for (std::size_t j = 0; j < std::min<std::size_t>(s.values.size(), 24); ++j) {
        text_truncated |= s.values[j].key.size() > 128 || s.values[j].value.size() > 256;
        if (j) {values += ',';}
        values += "{\"key\":"+trace::quote(s.values[j].key.substr(0, 128))+
          ",\"value\":"+trace::quote(s.values[j].value.substr(0, 256))+"}";
      }
      values += ']';
      event("\"event\":\"diagnostic\",\"stream\":"+trace::quote(stream)+
        ",\"stamp_ns\":"+trace::number(trace::stamp(msg.header.stamp.sec, msg.header.stamp.nanosec))+
        ",\"component\":"+trace::quote(s.name.substr(0, 128))+",\"level\":"+std::to_string(s.level)+
        ",\"reason\":"+trace::quote(s.message.substr(0, 256))+",\"values\":"+values+
        ",\"values_omitted\":"+std::to_string(s.values.size() > 24 ? s.values.size()-24 : 0)+
        ",\"text_truncated\":"+(text_truncated ? "true" : "false"));
    }
  }
  std::unique_ptr<trace::Writer> writer_;
  std::map<std::string, trace::History> histories_;
  std::optional<std::int64_t> clock_;
  std::uint64_t epoch_{};
  std::int64_t born_, tick_;
  double duration_{};
  bool limited_{};
  std::string odom_frame_, base_frame_, map_frame_;
  std::vector<rclcpp::SubscriptionBase::SharedPtr> subscriptions_;
  rclcpp::TimerBase::SharedPtr timer_;
};
}  // namespace dgbot_localization

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  try {
    auto recorder = std::make_shared<dgbot_localization::TimingRecorder>();
    rclcpp::spin(recorder);
    recorder->finish("observer_stopped");
    const auto result = recorder->result();
    rclcpp::shutdown(); return result;
  } catch (const std::exception & error) {
    std::cerr << "Timing recorder failed: " << error.what() << '\n';
    rclcpp::shutdown(); return 2;
  }
}
