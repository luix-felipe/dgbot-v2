"""Structural tests for the integrated factory simulation profile."""

import ast
from pathlib import Path
import xml.etree.ElementTree as ET

import yaml


PACKAGE_ROOT = Path(__file__).parents[1]
DESCRIPTION_ROOT = PACKAGE_ROOT.parent / 'description'
LAUNCH_FILE = PACKAGE_ROOT / 'launch' / 'factory_sim.launch.py'
RVIZ_FILE = PACKAGE_ROOT / 'rviz' / 'factory.rviz'
WORLD_FILE = DESCRIPTION_ROOT / 'worlds' / 'factory_floor.sdf'


def _launch_source():
    """Read the source and fail immediately if Python syntax is invalid."""
    source = LAUNCH_FILE.read_text(encoding='utf-8')
    ast.parse(source)
    return source


def _declared_defaults(source):
    """Extract literal launch defaults without starting ROS or Gazebo."""
    defaults = {}
    for node in ast.walk(ast.parse(source)):
        if not isinstance(node, ast.Call):
            continue
        if not isinstance(node.func, ast.Name):
            continue
        if node.func.id != 'DeclareLaunchArgument':
            continue
        name = node.args[0].value
        default = next(
            keyword.value for keyword in node.keywords
            if keyword.arg == 'default_value'
        )
        defaults[name] = default.value if isinstance(default, ast.Constant) else None
    return defaults


def test_factory_launch_composes_one_complete_simulation_and_rviz():
    """The profile must add visualization without duplicating authorities."""
    source = _launch_source()

    assert 'sim_sensors.launch.py' in source
    assert "package='rviz2'" in source
    assert "executable='rviz2'" in source
    assert "IfCondition(LaunchConfiguration('launch_rviz'))" in source

    for forbidden in (
        'robot_state_publisher',
        'ros2_control_node',
        'parameter_bridge',
        'mecanum_drive_controller',
    ):
        assert forbidden not in source


def test_factory_launch_has_safe_and_overridable_defaults():
    """The default pose must sit in the open east aisle and remain tunable."""
    source = _launch_source()
    defaults = _declared_defaults(source)

    assert "'factory_floor.sdf'" in source
    assert defaults['world_name'] == 'factory_floor'
    assert defaults['x'] == '4.0'
    assert defaults['y'] == '0.0'
    assert defaults['yaw'] == '3.14159265359'

    assert set(defaults) == {
        'model', 'payload_mass', 'world', 'world_name', 'gui', 'headless', 'paused',
        'launch_rviz', 'rviz_config', 'x', 'y', 'z', 'roll', 'pitch', 'yaw',
        'enable_odom_tf',
    }

    assert defaults['payload_mass'] == '0.0'
    assert defaults['enable_odom_tf'] == 'true'
    assert "'enable_odom_tf': LaunchConfiguration('enable_odom_tf')" in source


def test_factory_world_supports_all_robot_sensors():
    """The industrial scene must load both rendering and IMU systems."""
    world = ET.parse(WORLD_FILE).getroot().find('world')
    plugins = {plugin.attrib['name'] for plugin in world.findall('plugin')}

    assert world.attrib['name'] == 'factory_floor'
    physics = world.find('physics')
    assert float(physics.find('max_step_size').text) == 0.001
    assert float(physics.find('real_time_factor').text) == 1.0
    assert plugins == {
        'gz::sim::systems::Physics',
        'gz::sim::systems::UserCommands',
        'gz::sim::systems::SceneBroadcaster',
        'gz::sim::systems::Sensors',
        'gz::sim::systems::Imu',
    }
    model_names = {model.attrib['name'] for model in world.findall('model')}
    assert 'ground_plane' in model_names
    assert {'rack_row_a', 'rack_row_b', 'rack_row_c', 'rack_row_d'} <= model_names


def test_factory_rviz_observes_the_existing_ros_contract():
    """The RViz profile must only consume the established model and topics."""
    config = yaml.safe_load(RVIZ_FILE.read_text(encoding='utf-8'))
    manager = config['Visualization Manager']
    displays = manager['Displays']
    by_class = {display['Class']: display for display in displays}

    assert manager['Global Options']['Fixed Frame'] == 'odom'
    assert by_class['rviz_default_plugins/RobotModel']['Description Topic']['Value'] == (
        'robot_description'
    )
    assert by_class['rviz_default_plugins/LaserScan']['Topic']['Value'] == '/scan'
    assert by_class['rviz_default_plugins/PointCloud2']['Topic']['Value'] == (
        '/camera/depth/points'
    )
    assert by_class['rviz_default_plugins/Odometry']['Topic']['Value'] == '/odom/raw'
    assert by_class['rviz_default_plugins/Image']['Topic']['Value'] == (
        '/camera/color/image_raw'
    )

    for display_class in (
        'rviz_default_plugins/LaserScan',
        'rviz_default_plugins/PointCloud2',
        'rviz_default_plugins/Image',
    ):
        assert by_class[display_class]['Topic']['Reliability Policy'] == 'Best Effort'
