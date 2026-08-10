"""Scope and structure tests for the minimal Sprint 3 simulation."""

import ast
import xml.etree.ElementTree as ET
from pathlib import Path


PACKAGE_ROOT = Path(__file__).parents[1]
WORLD_FILE = PACKAGE_ROOT / 'worlds' / 'minimal_world.sdf'
LAUNCH_FILE = PACKAGE_ROOT / 'launch' / 'simulation.launch.py'
PACKAGE_FILE = PACKAGE_ROOT / 'package.xml'


def test_minimal_world_has_only_required_systems():
    """The Sprint 3 world must not load control or sensor systems."""
    world = ET.parse(WORLD_FILE).getroot().find('world')
    assert world is not None
    assert world.attrib['name'] == 'minimal_world'

    plugins = {plugin.attrib['name'] for plugin in world.findall('plugin')}
    assert plugins == {
        'gz::sim::systems::Physics',
        'gz::sim::systems::UserCommands',
        'gz::sim::systems::SceneBroadcaster',
    }

    models = world.findall('model')
    assert [model.attrib['name'] for model in models] == ['ground_plane']
    assert models[0].find('static').text == 'true'
    assert world.findall('.//sensor') == []


def test_minimal_world_declares_deterministic_physics():
    """Step size, real-time target and gravity must be explicit."""
    world = ET.parse(WORLD_FILE).getroot().find('world')
    physics = world.find('physics')

    assert float(physics.find('max_step_size').text) == 0.001
    assert float(physics.find('real_time_factor').text) == 1.0
    assert tuple(float(value) for value in world.find('gravity').text.split()) == (
        0.0,
        0.0,
        -9.80665,
    )


def test_simulation_launch_is_python_and_has_no_control_or_sensors():
    """The launch must remain Python and inside the Sprint 3 scope."""
    source = LAUNCH_FILE.read_text(encoding='utf-8')
    ast.parse(source)

    required = {
        'ros_gz_sim',
        'ros_gz_bridge',
        'robot_state_publisher',
        'minimal_world.sdf',
        '/clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock',
    }
    forbidden = {
        'gz_ros2_control',
        'mecanum_drive_controller',
        '/scan@',
        '/imu@',
        '/cmd_vel@',
        '/odom@',
    }

    assert all(value in source for value in required)
    assert all(value not in source for value in forbidden)


def test_package_exports_the_gazebo_mesh_resource_root():
    """Gazebo must resolve package mesh URIs after URDF-to-SDF conversion."""
    package = ET.parse(PACKAGE_FILE).getroot()
    gazebo_export = package.find('export/gazebo_ros')

    assert gazebo_export is not None
    assert gazebo_export.attrib['gazebo_model_path'] == '${prefix}/../'
