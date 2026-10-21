"""Scope and structure tests for the minimal Sprint 3 simulation."""

import ast
import importlib.util
from pathlib import Path
from types import SimpleNamespace
import xml.etree.ElementTree as ET

import pytest
from launch import LaunchContext
from launch.utilities import perform_substitutions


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


def test_gazebo_exit_does_not_repeat_shutdown_for_lifecycle_adapter():
    spec = importlib.util.spec_from_file_location('simulation_launch', LAUNCH_FILE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    event = SimpleNamespace(process_name='gazebo-2')
    assert len(module._gazebo_exited(event, SimpleNamespace(is_shutdown=False))) == 1
    assert module._gazebo_exited(event, SimpleNamespace(is_shutdown=True)) == []
    assert module._gazebo_exited(SimpleNamespace(process_name='spawner-3'),
                                 SimpleNamespace(is_shutdown=False)) == []


@pytest.mark.parametrize('gui,headless,server,egl', [
    ('true', 'false', False, False),
    ('false', 'false', True, False),
    ('true', 'true', True, True),
])
def test_gazebo_process_owns_server_and_selects_egl(monkeypatch, tmp_path, gui, headless, server, egl):
    monkeypatch.setenv('ROS_LOG_DIR', str(tmp_path/'ros'))
    spec = importlib.util.spec_from_file_location('simulation_launch', LAUNCH_FILE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, 'FindPackageShare', lambda _: SimpleNamespace(
        perform=lambda context: '/tmp/install/share/dgbot_description'))
    context = LaunchContext()
    context.launch_configurations.update(
        world='/tmp/world with spaces.sdf', gui=gui, headless=headless, paused='false')
    process = module._launch_gazebo(context)[-1]
    arguments = [perform_substitutions(context, part) for part in process.cmd]
    assert arguments[:2] == ['gz', 'sim']
    assert ('-s' in arguments) is server
    assert ('--headless-rendering' in arguments) is egl
    assert '/tmp/world with spaces.sdf' in arguments
    assert arguments[-2:] == ['--force-version', '8']
