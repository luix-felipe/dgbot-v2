"""Syntax and composition tests for the simulated sensor launch."""

import ast
from pathlib import Path


PACKAGE_ROOT = Path(__file__).parents[1]
LAUNCH_FILE = PACKAGE_ROOT / 'launch' / 'sim_sensors.launch.py'


def _source():
    source = LAUNCH_FILE.read_text(encoding='utf-8')
    ast.parse(source)
    return source


def test_launch_composes_the_existing_wheel_backend():
    """Sensor bringup must reuse, not reproduce, wheel orchestration."""
    source = _source()

    assert 'sim_control.launch.py' in source
    assert 'dgbot_sim_sensors.urdf.xacro' in source
    assert 'ros2_control_node' not in source
    assert 'mecanum_drive_controller' not in source


def test_launch_starts_one_yaml_configured_sensor_bridge():
    """The bridge must use the reviewed declarative topic mapping."""
    source = _source()

    assert "executable='parameter_bridge'" in source
    assert "name='sensor_bridge'" in source
    assert "'config_file': bridge_config" in source
    assert 'sim_bridge.yaml' in source


def test_launch_corrects_the_rgbd_cloud_before_publication():
    """The public cloud must contain ROS optical axes, not native GZ axes."""
    source = _source()

    assert "executable='rgbd_point_cloud_corrector'" in source
    assert "'input_topic': '/camera/depth/points_raw'" in source
    assert "'output_topic': '/camera/depth/points'" in source
    assert "'optical_frame_id': 'camera_color_optical_frame'" in source


def test_launch_provides_consistent_model_and_world_overrides():
    """The full profile must remain reusable by later bringup packages."""
    source = _source()

    for argument in (
        'model', 'payload_mass', 'world', 'world_name', 'gui', 'headless',
        'paused',
        'x', 'y', 'z', 'roll', 'pitch', 'yaw', 'enable_odom_tf',
    ):
        assert f"DeclareLaunchArgument('{argument}'" in source

    assert "'payload_mass': LaunchConfiguration('payload_mass')" in source
    assert "'enable_odom_tf': LaunchConfiguration('enable_odom_tf')" in source
