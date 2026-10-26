#include "traction_fixture.hpp"

#include <fstream>
#include <future>
#include <gtest/gtest.h>
#include <hardware_interface/component_parser.hpp>
#include <hardware_interface/system_interface.hpp>
#include <pluginlib/class_loader.hpp>
#include <rclcpp/rclcpp.hpp>
#include <std_srvs/srv/set_bool.hpp>
#include <yaml-cpp/yaml.h>

using namespace dgbot_hardware::traction;
using namespace traction_test;
using hardware_interface::CallbackReturn;
using hardware_interface::return_type;
namespace
{
class PolicyFile
{
public:
  explicit PolicyFile(int port, const std::string & host = "127.0.0.1")
  {
    char path[] = "/tmp/dgbot-traction-policy-XXXXXX";
    const int fd = mkstemp(path);
    if (fd < 0) {throw std::runtime_error("Cannot allocate test policy");}
    ::close(fd); path_ = path;
    auto root = YAML::LoadFile(TRACTION_TEST_POLICY); root["port"] = port; root["host"] = host;
    std::ofstream stream(path_); stream << root;
  }
  ~PolicyFile() {::unlink(path_.c_str());}
  const std::string & path() const {return path_;}
private:
  std::string path_;
};
hardware_interface::HardwareInfo description(const std::string & path)
{
  std::string xml = "<robot name='traction_fixture'><link name='base'/><ros2_control name='traction_fixture' type='system'>"
    "<hardware><plugin>dgbot_hardware/DgbotSystem</plugin><param name='policy_file'>" + path + "</param></hardware>";
  // Reverse declaration order: backend must bind names, never array positions.
  for (auto it = joints.rbegin(); it != joints.rend(); ++it) {
    xml += "<joint name='" + std::string(*it) + "'><command_interface name='velocity'/>"
      "<state_interface name='position'/><state_interface name='velocity'/></joint>";
  }
  xml += "</ros2_control>";
  for (const auto * joint : joints) {
    xml += "<link name='" + std::string(joint) + "_link'/><joint name='" + joint +
      "' type='continuous'><parent link='base'/><child link='" + joint + "_link'/><axis xyz='0 1 0'/></joint>";
  }
  xml += "</robot>";
  return hardware_interface::parse_control_resources_from_urdf(xml).front();
}
class Harness
{
public:
  Harness() : file(fixture.settings().port), loader("hardware_interface", "hardware_interface::SystemInterface")
  {
    plugin = loader.createSharedInstance("dgbot_hardware/DgbotSystem");
    executor = std::make_shared<rclcpp::executors::SingleThreadedExecutor>();
    hardware_interface::HardwareComponentParams params;
    params.hardware_info = description(file.path()); params.executor = executor;
    params.clock = std::make_shared<rclcpp::Clock>(RCL_SYSTEM_TIME);
    if (plugin->init(params) != CallbackReturn::SUCCESS) {throw std::runtime_error("Plugin init failed");}
    states = plugin->on_export_state_interfaces(); commands = plugin->on_export_command_interfaces();
    if (plugin->on_configure(rclcpp_lifecycle::State{}) != CallbackReturn::SUCCESS ||
      plugin->on_activate(rclcpp_lifecycle::State{}) != CallbackReturn::SUCCESS) {throw std::runtime_error("Plugin lifecycle failed");}
    if (!plugin->get_node()->get_node_base_interface()->get_associated_with_executor_atomic()) {
      executor->add_node(plugin->get_node());
    }
    probe = std::make_shared<rclcpp::Node>("traction_plugin_test"); executor->add_node(probe);
    client = probe->create_client<std_srvs::srv::SetBool>("/drive/set_enabled");
    spin = std::thread([this] {executor->spin();});
    // cancel() before spin() starts is not a shutdown barrier.
    if (!eventually([this] {return executor->is_spinning();})) {
      executor->cancel(); spin.join(); throw std::runtime_error("Test executor did not start");
    }
  }
  ~Harness()
  {
    executor->cancel(); if (spin.joinable()) {spin.join();}
    plugin->on_shutdown(rclcpp_lifecycle::State{}); plugin.reset();
  }
  bool cycle()
  {
    const rclcpp::Time time(0, 0, RCL_SYSTEM_TIME); const auto period = rclcpp::Duration::from_seconds(0.01);
    return plugin->read(time, period) == return_type::OK && plugin->write(time, period) == return_type::OK;
  }
  void command(const Wheels & wheels)
  {
    for (const auto & handle : commands) {
      for (std::size_t i = 0; i < 4; ++i) {
        if (handle->get_name() == std::string(joints[i]) + "/velocity") {(void)handle->set_value(wheels[i], false);}
      }
    }
  }
  bool enable(bool value)
  {
    if (!client->wait_for_service(std::chrono::seconds(1))) {return false;}
    cycle();
    auto request = std::make_shared<std_srvs::srv::SetBool::Request>(); request->data = value;
    auto future = client->async_send_request(request);
    const bool done = eventually([&] {
      cycle(); return future.wait_for(std::chrono::seconds(0)) == std::future_status::ready;
    });
    return done && future.get()->success;
  }
  double state(const std::string & name)
  {
    for (const auto & handle : states) {
      if (handle->get_name() == name) {return handle->get_optional().value_or(NAN);}
    }
    return NAN;
  }
  Fixture fixture;
  PolicyFile file;
  pluginlib::ClassLoader<hardware_interface::SystemInterface> loader;
  std::shared_ptr<hardware_interface::SystemInterface> plugin;
  std::vector<hardware_interface::StateInterface::ConstSharedPtr> states;
  std::vector<hardware_interface::CommandInterface::SharedPtr> commands;
  std::shared_ptr<rclcpp::executors::SingleThreadedExecutor> executor;
  std::shared_ptr<rclcpp::Node> probe;
  rclcpp::Client<std_srvs::srv::SetBool>::SharedPtr client;
  std::thread spin;
};
class DgbotPlugin : public ::testing::Test
{
public:
  static void SetUpTestSuite() {rclcpp::init(0, nullptr);}
  static void TearDownTestSuite() {rclcpp::shutdown();}
};
}  // namespace
TEST_F(DgbotPlugin, PluginlibLifecycleExportsNamedInterfacesAndNeverAutoArms)
{
  Harness h; EXPECT_EQ(h.commands.size(), 4u); EXPECT_EQ(h.states.size(), 8u);
  EXPECT_TRUE(h.cycle()); EXPECT_TRUE(h.fixture.writes().empty());
  EXPECT_FALSE(h.fixture.state().enabled);
  h.fixture.measured({0.1, -0.2, 0.3, -0.4});
  ASSERT_TRUE(eventually([&] {
    h.cycle(); return h.state("rear_right_wheel_joint/velocity") == -0.4;
  }));
  EXPECT_DOUBLE_EQ(h.state("front_left_wheel_joint/velocity"), 0.1);
  EXPECT_DOUBLE_EQ(h.state("front_right_wheel_joint/velocity"), -0.2);
}
TEST_F(DgbotPlugin, ArmServiceConfirmsAckBeforeAcceptingVelocity)
{
  Harness h; ASSERT_TRUE(h.enable(true));
  h.command({0.5, -0.5, 0.5, -0.5});
  ASSERT_TRUE(eventually([&] {h.cycle(); return h.state("front_left_wheel_joint/velocity") == 0.5;}));
  h.command({}); ASSERT_TRUE(h.enable(false)); EXPECT_FALSE(h.fixture.state().enabled);
}
TEST_F(DgbotPlugin, OutOfEnvelopeAndNonzeroBeforeArmReturnError)
{
  Harness h; h.command({0, 0, 2.001, 0}); EXPECT_FALSE(h.cycle());
  EXPECT_FALSE(h.enable(true)); EXPECT_FALSE(h.fixture.state().enabled);
}
TEST_F(DgbotPlugin, PartialWheelClaimsRejected)
{
  Harness h;
  EXPECT_EQ(h.plugin->prepare_command_mode_switch({"front_left_wheel_joint/velocity"}, {}), return_type::ERROR);
  std::vector<std::string> all;
  for (const auto * joint : joints) {all.push_back(std::string(joint) + "/velocity");}
  EXPECT_EQ(h.plugin->prepare_command_mode_switch(all, {}), return_type::OK);
  EXPECT_EQ(h.plugin->prepare_command_mode_switch({}, all), return_type::OK);
  all[0] = "front_left_wheel_joint/position";
  EXPECT_EQ(h.plugin->prepare_command_mode_switch(all, {}), return_type::ERROR);
}
TEST_F(DgbotPlugin, FrozenAcquisitionReturnsErrorAndDeactivationCannotClaimStop)
{
  Harness h; ASSERT_TRUE(h.enable(true)); h.fixture.fault(Fault::frozen);
  EXPECT_TRUE(eventually([&] {return !h.cycle();}));
  EXPECT_EQ(h.plugin->on_deactivate(rclcpp_lifecycle::State{}), CallbackReturn::ERROR);
}
TEST_F(DgbotPlugin, InEnvelopeNonzeroBeforeArmLatchesFault)
{
  Harness h; h.command({0.1, 0.1, 0.1, 0.1});
  EXPECT_TRUE(eventually([&] {return !h.cycle();})); EXPECT_FALSE(h.enable(true));
  for (const auto & command : h.fixture.writes()) {EXPECT_EQ(command.op, Op::inhibit);}
}
TEST_F(DgbotPlugin, LostAckReturnsServiceFailureAndNoAutoRecovery)
{
  Harness h; h.fixture.fault(Fault::lost_ack);
  EXPECT_FALSE(h.enable(true)); EXPECT_FALSE(h.enable(true));
  EXPECT_TRUE(eventually([&] {return !h.cycle();}));
}
TEST_F(DgbotPlugin, InitializationRejectsPhysicalPolicyAndWrongJoints)
{
  Fixture fixture; PolicyFile file(fixture.settings().port, "192.0.2.1");
  pluginlib::ClassLoader<hardware_interface::SystemInterface> loader("hardware_interface", "hardware_interface::SystemInterface");
  auto plugin = loader.createSharedInstance("dgbot_hardware/DgbotSystem");
  hardware_interface::HardwareComponentParams params;
  params.clock = std::make_shared<rclcpp::Clock>(RCL_SYSTEM_TIME);
  params.hardware_info = description(file.path());
  EXPECT_EQ(plugin->init(params), CallbackReturn::ERROR);
  params.hardware_info.joints[0].name = "unexpected_joint";
  plugin = loader.createSharedInstance("dgbot_hardware/DgbotSystem");
  EXPECT_EQ(plugin->init(params), CallbackReturn::ERROR);
  EXPECT_TRUE(fixture.writes().empty());
}
