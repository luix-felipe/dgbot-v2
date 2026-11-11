// Test-only comparison of installed upstream planners on hypothetical maps.
// No controller, action server, sensor, TF publisher or velocity output exists.
#include <chrono>
#include <cmath>
#include <fstream>
#include <iomanip>
#include <memory>
#include <stdexcept>
#include <string>
#include <vector>

#include "nav2_costmap_2d/costmap_2d_ros.hpp"
#include "nav2_navfn_planner/navfn_planner.hpp"
#include "nav2_smac_planner/smac_planner_lattice.hpp"
#include "nav2_util/lifecycle_node.hpp"
#include "rclcpp/rclcpp.hpp"
#include "tf2/utils.hpp"
#include "tf2_geometry_msgs/tf2_geometry_msgs.hpp"

namespace
{
bool footprint_valid(const nav_msgs::msg::Path & path, nav2_costmap_2d::Costmap2D & map)
{
  // Independent dense occupied-cell check of a SYNTHETIC 0.8 x 0.3 m rectangle.
  // Sampling bound is 1 cm translation / 0.025 rad, not a swept-volume proof.
  if (path.poses.empty()) {return false;}
  auto valid = [&map](double x, double y, double yaw) {
      for (int ix = -40; ix <= 40; ix += 2) {
        for (int iy = -15; iy <= 15; ++iy) {
          const double dx = ix*0.01, dy = iy*0.01;
          unsigned mx, my;
          if (!map.worldToMap(x+dx*std::cos(yaw)-dy*std::sin(yaw),
              y+dx*std::sin(yaw)+dy*std::cos(yaw), mx, my) || map.getCost(mx, my) >= 253) {return false;}
        }
      }
      return true;
    };
  for (std::size_t i = 0; i < path.poses.size(); ++i) {
    const auto & p = path.poses[i].pose;
    if (!valid(p.position.x, p.position.y, tf2::getYaw(p.orientation))) {return false;}
    if (!i) {continue;}
    const auto & previous = path.poses[i-1].pose;
    const auto dx = p.position.x-previous.position.x, dy = p.position.y-previous.position.y;
    const double yaw = tf2::getYaw(previous.orientation);
    const double delta = std::remainder(tf2::getYaw(p.orientation)-yaw, 2*M_PI);
    const auto steps = static_cast<unsigned>(std::ceil(std::max(std::hypot(dx, dy)/0.01, std::abs(delta)/0.025)))+1;
    for (unsigned j = 1; j < steps; ++j) {
      const double fraction = static_cast<double>(j)/steps;
      if (!valid(previous.position.x+fraction*dx, previous.position.y+fraction*dy, yaw+fraction*delta)) {return false;}
    }
  }
  return true;
}
}  // namespace

int main(int argc, char ** argv)
{
  if (argc != 3) {return 2;}
  const std::string primitives = argv[1], output = argv[2];
  rclcpp::init(argc, argv); int exit_code = 0;
  try {
    auto node = std::make_shared<nav2_util::LifecycleNode>("planner_probe", "/autonomy/offline/benchmark");
    auto costmap = std::make_shared<nav2_costmap_2d::Costmap2DROS>(
      "fixture_costmap", "/autonomy/offline/benchmark", "fixture_costmap", false);
    const std::vector<rclcpp::Parameter> parameters{
      {"global_frame", "fixture_map"}, {"robot_base_frame", "fixture_base"},
      {"plugins", std::vector<std::string>{}}, {"resolution", 0.05}, {"width", 10}, {"height", 10},
      {"origin_x", 0.0}, {"origin_y", 0.0}, {"track_unknown_space", false},
      {"footprint", "[[0.4,0.15],[0.4,-0.15],[-0.4,-0.15],[-0.4,0.15]]"}, {"footprint_padding", 0.0}};
    for (const auto & result : costmap->set_parameters(parameters)) {
      if (!result.successful) {throw std::runtime_error(result.reason);}
    }
    if (costmap->on_configure(rclcpp_lifecycle::State()) != nav2_util::CallbackReturn::SUCCESS) {
      throw std::runtime_error("Fixture costmap configure failed");
    }
    node->declare_parameter("GridBased.allow_unknown", false);
    node->declare_parameter("GridBased.use_astar", true);
    node->declare_parameter("GridBased.tolerance", 0.05);
    node->declare_parameter("Lattice.lattice_filepath", primitives);
    node->declare_parameter("Lattice.allow_unknown", false);
    node->declare_parameter("Lattice.max_planning_time", 1.0);
    node->declare_parameter("Lattice.tolerance", 0.05);
    node->declare_parameter("Lattice.smooth_path", false);
    node->declare_parameter("Lattice.lookup_table_size", 5.0);
    auto tf = std::make_shared<tf2_ros::Buffer>(node->get_clock());
    nav2_navfn_planner::NavfnPlanner navfn;
    nav2_smac_planner::SmacPlannerLattice lattice;
    navfn.configure(node, "GridBased", tf, costmap); lattice.configure(node, "Lattice", tf, costmap);
    navfn.activate(); lattice.activate();
    std::ofstream stream(output); if (!stream) {throw std::runtime_error("Cannot write benchmark result");}
    stream << std::setprecision(9) << "{\"kind\":\"synthetic_planner_smoke_benchmark\",\"physical_release\":false,\"results\":[";
    bool first = true;
    for (int scenario = 0; scenario < 3; ++scenario) {
      auto & map = *costmap->getCostmap();
      for (unsigned x = 0; x < map.getSizeInCellsX(); ++x) {
        for (unsigned y = 0; y < map.getSizeInCellsY(); ++y) {
          // A 40 cm corridor; the third case deliberately starts with a
          // rotated footprint that cannot fit, despite a free center cell.
          map.setCost(x, y, scenario && (y < 96 || y > 103) ? 254 : 0);
        }
      }
      geometry_msgs::msg::PoseStamped start, goal;
      start.header.frame_id = goal.header.frame_id = "fixture_map";
      start.pose.position.x = 2; start.pose.position.y = scenario ? 5 : 2;
      goal.pose.position.x = 8; goal.pose.position.y = scenario ? 5 : 8;
      const double yaw = scenario == 2 ? M_PI/2 : 0;
      start.pose.orientation.z = goal.pose.orientation.z = std::sin(yaw/2);
      start.pose.orientation.w = goal.pose.orientation.w = std::cos(yaw/2);
      for (int algorithm = 0; algorithm < 2; ++algorithm) {
        nav_msgs::msg::Path path;
        const auto before = std::chrono::steady_clock::now();
        std::string error;
        try {path = algorithm ? lattice.createPlan(start, goal, [] {return false;}) :
            navfn.createPlan(start, goal, [] {return false;});}
        catch (const std::exception &) {error = "planner_rejected_fixture";}
        const double elapsed = std::chrono::duration<double>(std::chrono::steady_clock::now()-before).count();
        double length = 0;
        for (std::size_t i = 1; i < path.poses.size(); ++i) {
          const auto & a = path.poses[i-1].pose.position, b = path.poses[i].pose.position;
          length += std::hypot(a.x-b.x, a.y-b.y);
        }
        if (!first) {stream << ",";} first = false;
        stream << "{\"scenario\":" << scenario << ",\"planner\":\"" << (algorithm ? "LatticeOmni" : "NavFn")
               << "\",\"poses\":" << path.poses.size() << ",\"sampled_footprint_valid\":"
               << (footprint_valid(path, map) ? "true" : "false") << ",\"wall_seconds\":" << elapsed
               << ",\"length_m\":" << length << ",\"error\":\"" << error << "\"}";
      }
    }
    stream << "]}\n"; stream.close();
    navfn.deactivate(); lattice.deactivate(); navfn.cleanup(); lattice.cleanup();
    costmap->on_cleanup(rclcpp_lifecycle::State());
  } catch (const std::exception & error) {
    RCLCPP_ERROR(rclcpp::get_logger("planner_probe"), "%s", error.what()); exit_code = 2;
  }
  rclcpp::shutdown(); return exit_code;
}
