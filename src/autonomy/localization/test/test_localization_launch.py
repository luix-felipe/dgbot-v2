"""Composition tests for the simulated localization profile."""

import ast
from pathlib import Path

import yaml


PACKAGE_ROOT = Path(__file__).parents[1]
LAUNCH_FILE = PACKAGE_ROOT / 'launch' / 'localization_sim.launch.py'
BRIDGE_FILE = PACKAGE_ROOT / 'config' / 'ground_truth_bridge.yaml'


def _source():
    source = LAUNCH_FILE.read_text(encoding='utf-8')
    ast.parse(source)
    return source


def test_launch_reuses_factory_profile_and_starts_one_ekf():
    source = _source()

    assert 'factory_sim.launch.py' in source
    assert "package='robot_localization'" in source
    assert "executable='ekf_node'" in source
    assert "name='ekf_filter_node'" in source
    assert source.count("executable='ekf_node'") == 1
    assert "'use_sim_time': True" in source


def test_launch_transfers_tf_authority_to_the_ekf():
    source = _source()

    assert "'enable_odom_tf': 'false'" in source
    assert 'odom -> base_footprint' in source


def test_launch_exposes_observer_and_payload_controls():
    source = _source()

    for argument in (
        'payload_mass', 'gui', 'headless', 'paused', 'launch_rviz',
        'rviz_config', 'odometry_topic', 'imu_topic',
        'x', 'y', 'z', 'roll', 'pitch', 'yaw',
    ):
        assert f"DeclareLaunchArgument('{argument}'" in source

    assert '/odometry/filtered' in source
    assert 'localization_ground_truth_bridge' in source
    assert "('cmd_vel', '/cmd_vel/safe')" in source
    assert "'odom0': LaunchConfiguration('odometry_topic')" in source
    assert "'imu0': LaunchConfiguration('imu_topic')" in source


def test_health_monitor_observes_the_same_inputs_as_the_ekf():
    source = _source()
    assert "executable='localization_health_monitor'" in source
    assert "'odometry_topic': LaunchConfiguration('odometry_topic')" in source
    assert "'imu_topic': LaunchConfiguration('imu_topic')" in source


def test_ground_truth_is_observation_only():
    bridge = yaml.safe_load(BRIDGE_FILE.read_text(encoding='utf-8'))

    assert bridge == [{
        'ros_topic_name': '/ground_truth/odom',
        'gz_topic_name': '/model/dgbot/ground_truth',
        'ros_type_name': 'nav_msgs/msg/Odometry',
        'gz_type_name': 'gz.msgs.Odometry',
        'direction': 'GZ_TO_ROS',
        'lazy': False,
    }]
