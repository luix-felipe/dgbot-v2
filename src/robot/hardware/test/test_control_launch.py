"""Syntax and scope tests for DGBOT wheel-control launches."""

import ast
from pathlib import Path


PACKAGE_ROOT = Path(__file__).parents[1]
LAUNCH_ROOT = PACKAGE_ROOT / 'launch'


def _source(name):
    source = (LAUNCH_ROOT / name).read_text(encoding='utf-8')
    ast.parse(source)
    return source


def test_mock_launch_uses_standalone_controller_manager():
    """Mock runs without Gazebo and owns one controller manager."""
    source = _source('mock_control.launch.py')

    assert 'ros2_control_node' in source
    assert 'dgbot_mock.urdf.xacro' in source
    assert 'gz_ros2_control' not in source
    assert "use_sim_time': False" in source


def test_sim_launch_reuses_the_validated_minimal_simulation():
    """Sim composes the existing world instead of duplicating its launch."""
    source = _source('sim_control.launch.py')

    assert 'simulation.launch.py' in source
    assert 'dgbot_sim.urdf.xacro' in source
    assert 'mecanum_contact:=true' in source
    assert 'ros2_control_node' not in source
    assert 'use_sim_time:=true' in source


def test_both_profiles_preserve_the_external_motion_api():
    """Backend selection must preserve command and odometry names."""
    for launch_file in ('mock_control.launch.py', 'sim_control.launch.py'):
        source = _source(launch_file)
        assert '~/reference:=cmd_vel/safe' in source
        assert '~/odometry:=odom/raw' in source
        assert '~/tf_odometry:=/tf' in source
        assert "LaunchConfiguration('enable_odom_tf')" in source
        assert "-p enable_odom_tf:=" in source


def test_both_profiles_propagate_the_optional_payload():
    """Mock and Gazebo profiles must describe the same loaded robot."""
    for launch_file in ('mock_control.launch.py', 'sim_control.launch.py'):
        source = _source(launch_file)
        assert "'payload_mass'" in source
        assert 'payload_mass:=' in source


def test_both_profiles_allow_tf_authority_transfer():
    """A localization profile must be able to make the EKF the sole TF owner."""
    for launch_file in ('mock_control.launch.py', 'sim_control.launch.py'):
        source = _source(launch_file)
        assert "'enable_odom_tf'" in source
        assert "default_value='true'" in source


def test_validation_launch_selects_one_backend_and_propagates_failure():
    """The automatic gate must own backend selection and pass/fail shutdown."""
    source = _source('validate_motion.launch.py')

    assert "backend not in ('mock', 'sim')" in source
    assert "'run_validation': True" in source
    assert "'command_topic': 'cmd_vel/test'" in source
    assert "safety_share" in source
    assert "'allow_test_source': 'true'" in source
    assert 'OnProcessExit' in source
    assert 'event.returncode != 0' in source
    assert 'ground_truth_bridge' in source


def test_extended_motion_is_opt_in_and_reads_controller_geometry():
    source = _source('validate_motion.launch.py')
    for name in ('include_diagonals', 'include_combined'):
        assert f"'{name}', default_value='false'" in source
        assert f"LaunchConfiguration('{name}'), value_type=bool" in source
    assert 'config/controllers.yaml' in source
    assert 'sum_of_robot_center_projection_on_X_Y_axis' in source
    assert "'kinematic_projection': projection" in source
