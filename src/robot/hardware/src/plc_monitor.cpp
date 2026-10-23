#include "dgbot_hardware/industrial.hpp"

#include <algorithm>
#include <atomic>
#include <chrono>
#include <cmath>
#include <condition_variable>
#include <iomanip>
#include <mutex>
#include <sstream>
#include <thread>

#include "diagnostic_msgs/msg/diagnostic_array.hpp"
#include "rclcpp/rclcpp.hpp"
#include "std_srvs/srv/trigger.hpp"

namespace dgbot_hardware::industrial
{
namespace
{
double steady()
{
  return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count();
}
std::string number(double value)
{
  std::ostringstream stream; stream << std::setprecision(17) << value; return stream.str();
}
struct Sample
{
  std::vector<double> values;
  std::vector<bool> valid;
  double acquired{0}, heartbeat_progress{0};
  bool connected{false};
  std::uint64_t attempts{0}, cycles{0}, connections{0};
  std::string error{"no_sample"};
};
}  // namespace

class PlcMonitor : public rclcpp::Node
{
public:
  PlcMonitor() : Node("plc_monitor")
  {
    if (get_parameter("use_sim_time").as_bool()) {throw std::runtime_error("Commissioning requires system time");}
    settings_.mode = parameter<std::string>("transport", "mock_tcp");
    settings_.host = parameter<std::string>("host", "");
    const auto port = parameter<std::int64_t>("port", 0);
    const auto unit = parameter<std::int64_t>("unit_id", 1);
    if (port < 1 || port > 65535 || unit < 0 || unit > 255) {throw std::runtime_error("Invalid TCP port/unit_id");}
    settings_.port = static_cast<int>(port); settings_.unit_id = static_cast<int>(unit);
    settings_.timeout = parameter<double>("response_timeout", 0.1);
    settings_.allow_physical_reads = parameter<bool>("allow_physical_reads", false);
    map_ = load_map(parameter<std::string>("map_file", ""));
    validate_endpoint(settings_, map_);
    const auto policy_kind = parameter<std::string>("policy_kind", "synthetic");
    if (policy_kind != map_.kind) {throw std::runtime_error("Communication policy must match the map kind");}
    if (settings_.mode == "physical_tcp") {
      const auto & overrides = get_node_parameters_interface()->get_parameter_overrides();
      for (const auto & key : {"unit_id", "policy_kind", "response_timeout", "poll_hz",
          "stale_timeout", "heartbeat_timeout", "reconnect_initial", "reconnect_max"})
      {
        if (!overrides.count(key)) {throw std::runtime_error(std::string("Physical profile requires explicit parameter: ") + key);}
      }
    }
    const double frequency = parameter<double>("poll_hz", 10.0);
    stale_timeout_ = parameter<double>("stale_timeout", 0.5);
    heartbeat_timeout_ = parameter<double>("heartbeat_timeout", 0.75);
    reconnect_initial_ = parameter<double>("reconnect_initial", 0.1);
    reconnect_max_ = parameter<double>("reconnect_max", 1.0);
    if (!std::isfinite(frequency) || frequency < 1 || frequency > 100 ||
      !std::isfinite(stale_timeout_) || stale_timeout_ <= settings_.timeout || stale_timeout_ > 30 ||
      !std::isfinite(heartbeat_timeout_) || heartbeat_timeout_ <= 0 || heartbeat_timeout_ > 30 ||
      !std::isfinite(reconnect_initial_) || reconnect_initial_ < 0.01 ||
      !std::isfinite(reconnect_max_) || reconnect_max_ < reconnect_initial_ || reconnect_max_ > 30)
    {throw std::runtime_error("Invalid polling/freshness/reconnection policy");}
    period_ = 1.0 / frequency;
    sample_.values.resize(map_.fields.size()); sample_.valid.resize(map_.fields.size(), false);
    // Configuration is immutable, including ROS time. Restart to change a map/target.
    immutable_ = add_on_set_parameters_callback([](const auto &) {
        rcl_interfaces::msg::SetParametersResult result;
        result.successful = false; result.reason = "Commissioning configuration is immutable; restart required";
        return result;
      });
    diagnostics_ = create_publisher<diagnostic_msgs::msg::DiagnosticArray>("diagnostics", 10);
    health_ = create_service<std_srvs::srv::Trigger>("hardware/plc/health", [this](
        const std_srvs::srv::Trigger::Request::SharedPtr,
        std_srvs::srv::Trigger::Response::SharedPtr response) {
        auto statuses = status(snapshot());
        response->success = std::all_of(statuses.begin(), statuses.end(), [](const auto & item) {return item.level == 0;});
        response->message = response->success ? "Read-only communication healthy; NOT motion permission" : "Read-only communication unhealthy";
      });
    timer_ = create_wall_timer(std::chrono::milliseconds(100), [this]() {
        diagnostic_msgs::msg::DiagnosticArray message;
        message.header.stamp = now(); message.status = status(snapshot()); diagnostics_->publish(message);
      });
    RCLCPP_INFO(get_logger(), "READ_ONLY map=%s kind=%s transport=%s; no actuator interfaces",
      map_.id.c_str(), map_.kind.c_str(), settings_.mode.c_str());
    worker_ = std::thread([this]() {run();});
  }
  ~PlcMonitor() override
  {
    stop_ = true; wake_.notify_all();
    if (worker_.joinable()) {worker_.join();}
  }
private:
  template<typename T> T parameter(const std::string & name, const T & value)
  {
    rcl_interfaces::msg::ParameterDescriptor description; description.read_only = true;
    return declare_parameter<T>(name, value, description);
  }
  Sample snapshot()
  {
    std::lock_guard<std::mutex> lock(mutex_); return sample_;
  }
  std::vector<diagnostic_msgs::msg::DiagnosticStatus> status(const Sample & sample)
  {
    using Status = diagnostic_msgs::msg::DiagnosticStatus;
    std::vector<Status> result;
    const double wall = steady();
    const bool recent = sample.acquired > 0 && wall - sample.acquired <= stale_timeout_;
    const bool heartbeat = sample.heartbeat_progress > 0 && wall - sample.heartbeat_progress <= heartbeat_timeout_;
    for (const auto & component : {"plc", "front_left", "front_right", "rear_left", "rear_right"}) {
      Status entry;
      entry.name = std::string("dgbot_hardware/") + (std::string(component) == "plc" ? "plc" : std::string("drive/") + component);
      entry.hardware_id = map_.kind + ":" + map_.id + ":" + component;
      entry.level = Status::OK; entry.message = "healthy_read_only";
      if (sample.acquired == 0) {entry.level = Status::STALE; entry.message = "no_sample:" + sample.error;}
      else if (!sample.connected) {entry.level = Status::ERROR; entry.message = "disconnected:" + sample.error;}
      else if (!recent) {entry.level = Status::STALE; entry.message = "sample_expired";}
      else if (!heartbeat) {
        entry.level = Status::ERROR;
        entry.message = sample.heartbeat_progress == 0 ? "plc_heartbeat_unverified" : "plc_heartbeat_stalled";
      }
      auto add = [&entry](const std::string & key, const std::string & value) {
          diagnostic_msgs::msg::KeyValue item; item.key = key; item.value = value; entry.values.push_back(item);
        };
      add("read_only", "true"); add("motion_permission", "false");
      add("transport", settings_.mode); add("map_id", map_.id); add("map_revision", map_.revision);
      add("map_kind", map_.kind); add("expected_program_version", map_.program_version);
      add("connected", sample.connected ? "true" : "false");
      add("data_age_s", sample.acquired == 0 ? "unknown" : number(wall - sample.acquired));
      add("heartbeat_age_s", sample.heartbeat_progress == 0 ? "unknown" : number(wall - sample.heartbeat_progress));
      add("read_attempts", std::to_string(sample.attempts)); add("successful_cycles", std::to_string(sample.cycles));
      add("connections", std::to_string(sample.connections)); add("last_error", sample.error);
      for (std::size_t index = 0; index < map_.fields.size(); ++index) {
        const auto & field = map_.fields[index];
        if (field.component != component) {continue;}
        const bool valid = sample.valid[index] && sample.connected && recent && heartbeat;
        add(field.name + ".valid", valid ? "true" : "false");
        add(field.name + ".value", sample.valid[index] ? number(sample.values[index]) : "invalid");
        add(field.name + ".unit", field.unit);
        if (entry.level != Status::OK) {continue;}
        if (!sample.valid[index]) {entry.level = Status::ERROR; entry.message = "invalid:" + field.name;}
        else if ((field.role == "running" || field.role == "ready") && sample.values[index] != 1) {
          entry.level = Status::ERROR; entry.message = field.role == "running" ? "plc_not_running" : "drive_not_ready";
        } else if (field.role == "fault" && sample.values[index] != 0) {
          entry.level = Status::ERROR; entry.message = "drive_fault";
        }
      }
      result.push_back(entry);
    }
    return result;
  }
  void wait(double duration)
  {
    if (duration <= 0) {return;}
    std::unique_lock<std::mutex> lock(wait_mutex_);
    wake_.wait_for(lock, std::chrono::duration<double>(duration), [this]() {return stop_.load();});
  }
  void run()
  {
    // This thread owns the context/socket; no I/O runs inside ROS callbacks.
    try {
      ReadOnlyTcp client(settings_);
      bool connected = false;
      double backoff = reconnect_initial_;
      double last_heartbeat = -1;
      while (!stop_) {
        const double begin = steady();
        try {
          if (!connected) {
            client.connect(); connected = true;
            std::lock_guard<std::mutex> lock(mutex_); ++sample_.connections;
          }
          std::vector<double> values(map_.fields.size(), 0);
          std::vector<bool> valid(map_.fields.size(), false);
          std::string decode_error;
          for (const auto & block : map_.blocks) {
            if (stop_) {break;}
            {std::lock_guard<std::mutex> lock(mutex_); ++sample_.attempts;}
            const auto words = client.read(block);
            for (const auto index : block.fields) {
              const auto & field = map_.fields[index];
              const auto offset = field.address - block.address;
              try {
                values[index] = decode(field, std::vector<std::uint16_t>(
                    words.begin() + offset, words.begin() + offset + field.words));
                valid[index] = true;
              } catch (const std::exception & error) {decode_error = error.what();}
            }
          }
          if (stop_) {break;}
          {
            std::lock_guard<std::mutex> lock(mutex_);
            for (std::size_t i = 0; i < map_.fields.size(); ++i) {
              if (map_.fields[i].role == "heartbeat" && valid[i] && values[i] != last_heartbeat) {
                // A first value is only a baseline, not proof of PLC progress.
                if (last_heartbeat >= 0) {sample_.heartbeat_progress = steady();}
                last_heartbeat = values[i];
              }
            }
            sample_.values = std::move(values); sample_.valid = std::move(valid);
            sample_.connected = true; sample_.acquired = begin;
            sample_.error = decode_error; ++sample_.cycles;
          }
          backoff = reconnect_initial_;
          wait(period_ - (steady() - begin));
        } catch (const std::exception & error) {
          client.close(); connected = false; last_heartbeat = -1;
          {
            std::lock_guard<std::mutex> lock(mutex_);
            sample_.connected = false; sample_.heartbeat_progress = 0; sample_.error = error.what();
          }
          wait(backoff); backoff = std::min(reconnect_max_, backoff * 2);
        }
      }
    } catch (const std::exception & error) {
      std::lock_guard<std::mutex> lock(mutex_); sample_.connected = false; sample_.error = error.what();
    }
  }

  RegisterMap map_; TcpSettings settings_; Sample sample_;
  double period_, stale_timeout_, heartbeat_timeout_, reconnect_initial_, reconnect_max_;
  std::mutex mutex_, wait_mutex_;
  std::condition_variable wake_; std::atomic<bool> stop_{false}; std::thread worker_;
  rclcpp::Publisher<diagnostic_msgs::msg::DiagnosticArray>::SharedPtr diagnostics_;
  rclcpp::Service<std_srvs::srv::Trigger>::SharedPtr health_;
  rclcpp::TimerBase::SharedPtr timer_;
  rclcpp::node_interfaces::OnSetParametersCallbackHandle::SharedPtr immutable_;
};
}  // namespace dgbot_hardware::industrial

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  int result = 0;
  try {rclcpp::spin(std::make_shared<dgbot_hardware::industrial::PlcMonitor>());}
  catch (const std::exception & error) {RCLCPP_FATAL(rclcpp::get_logger("plc_monitor"), "%s", error.what()); result = 1;}
  rclcpp::shutdown(); return result;
}
