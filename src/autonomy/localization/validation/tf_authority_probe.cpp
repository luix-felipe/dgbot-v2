// Finite-test observer only: no TF, sensor or motion publishers.
#include <array>
#include <iostream>
#include <memory>
#include <set>
#include <string>
#include "rclcpp/rclcpp.hpp"
#include "tf2_msgs/msg/tf_message.hpp"

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  auto node = std::make_shared<rclcpp::Node>("sprint8_tf_probe");
  std::array<std::set<std::string>, 2> publishers;
  bool duplicate = false;
  auto subscription = node->create_subscription<tf2_msgs::msg::TFMessage>(
    "/tf", rclcpp::QoS(100).reliable(),
    [&](tf2_msgs::msg::TFMessage::ConstSharedPtr msg, const rclcpp::MessageInfo & info) {
      for (const auto & tf : msg->transforms) {
        int index = -1;
        if (tf.header.frame_id == "map" && tf.child_frame_id == "odom") {index = 0;}
        if (tf.header.frame_id == "odom" && tf.child_frame_id == "base_footprint") {index = 1;}
        if (index < 0) {continue;}
        const auto & gid = info.get_rmw_message_info().publisher_gid;
        publishers[index].insert(std::string(
          reinterpret_cast<const char *>(gid.data), sizeof(gid.data)));
        if (publishers[index].size() > 1) {
          duplicate = true;
          rclcpp::shutdown();
          return;
        }
      }
    });
  rclcpp::spin(node);
  const bool pass = !duplicate && publishers[0].size() == 1 && publishers[1].size() == 1;
  std::cout << "TF_AUTHORITY_" << (pass ? "PASS" : "FAIL")
            << " map->odom=" << publishers[0].size()
            << " odom->base_footprint=" << publishers[1].size() << std::endl;
  rclcpp::shutdown();
  return pass ? 0 : 1;
}
