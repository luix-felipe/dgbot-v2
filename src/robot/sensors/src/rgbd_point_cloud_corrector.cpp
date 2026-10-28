#include <functional>
#include <memory>
#include <stdexcept>
#include <string>
#include <utility>

#include "rclcpp/rclcpp.hpp"
#include "sensor_msgs/msg/point_cloud2.hpp"
#include "sensor_msgs/point_cloud2_iterator.hpp"

namespace dgbot_sensors
{

// Gazebo Harmonic publishes RGB-D points in its native sensor convention:
// +X forward, +Y left and +Z up. ROS optical frames use +Z forward, +X right
// and +Y down, so changing only frame_id would rotate the cloud in RViz.
// Simulation-only axis correction, not an extrinsic calibration. Do not chain
// it after a physical driver already publishing points in optical convention.
class RgbdPointCloudCorrector : public rclcpp::Node
{
public:
  RgbdPointCloudCorrector()
  : Node("rgbd_point_cloud_corrector")
  {
    const auto input_topic = declare_parameter<std::string>(
      "input_topic", "/camera/depth/points_raw");
    const auto output_topic = declare_parameter<std::string>(
      "output_topic", "/camera/depth/points");
    optical_frame_id_ = declare_parameter<std::string>(
      "optical_frame_id", "camera_color_optical_frame");

    // Match the SENSOR_DATA profile configured in sim_bridge.yaml; physical
    // driver QoS must be evaluated separately rather than inherited from here.
    publisher_ = create_publisher<sensor_msgs::msg::PointCloud2>(
      output_topic, rclcpp::SensorDataQoS());
    subscription_ = create_subscription<sensor_msgs::msg::PointCloud2>(
      input_topic,
      rclcpp::SensorDataQoS(),
      std::bind(
        &RgbdPointCloudCorrector::correct_and_publish,
        this,
        std::placeholders::_1));

    RCLCPP_INFO(
      get_logger(),
      "Correcting RGB-D cloud axes: %s -> %s (%s)",
      input_topic.c_str(), output_topic.c_str(), optical_frame_id_.c_str());
  }

private:
  void correct_and_publish(sensor_msgs::msg::PointCloud2::UniquePtr cloud)
  {
    try {
      sensor_msgs::PointCloud2Iterator<float> x(*cloud, "x");
      sensor_msgs::PointCloud2Iterator<float> y(*cloud, "y");
      sensor_msgs::PointCloud2Iterator<float> z(*cloud, "z");

      // Gazebo (x, y, z) -> ROS optical (-y, -z, x).
      for (; x != x.end(); ++x, ++y, ++z) {
        const float gazebo_x = *x;
        const float gazebo_y = *y;
        const float gazebo_z = *z;
        *x = -gazebo_y;
        *y = -gazebo_z;
        *z = gazebo_x;
      }
    } catch (const std::runtime_error & error) {
      RCLCPP_ERROR_THROTTLE(
        get_logger(), *get_clock(), 5000,
        "RGB-D cloud does not contain float x/y/z fields: %s", error.what());
      return;
    }

    // Coordinates have already been converted; preserve the acquisition stamp.
    cloud->header.frame_id = optical_frame_id_;
    publisher_->publish(std::move(cloud));
  }

  std::string optical_frame_id_;
  rclcpp::Publisher<sensor_msgs::msg::PointCloud2>::SharedPtr publisher_;
  rclcpp::Subscription<sensor_msgs::msg::PointCloud2>::SharedPtr subscription_;
};

}  // namespace dgbot_sensors

int main(int argc, char * argv[])
{
  rclcpp::init(argc, argv);
  rclcpp::spin(std::make_shared<dgbot_sensors::RgbdPointCloudCorrector>());
  rclcpp::shutdown();
  return 0;
}
