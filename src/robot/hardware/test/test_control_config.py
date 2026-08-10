"""Tests for the DGBOT controller manager configuration."""

from pathlib import Path

import yaml


PACKAGE_ROOT = Path(__file__).parents[1]
CONFIG_FILE = PACKAGE_ROOT / 'config' / 'controllers.yaml'
WHEEL_PARAMETERS = {
    'front_left_wheel_command_joint_name': 'front_left_wheel_joint',
    'front_right_wheel_command_joint_name': 'front_right_wheel_joint',
    'rear_left_wheel_command_joint_name': 'rear_left_wheel_joint',
    'rear_right_wheel_command_joint_name': 'rear_right_wheel_joint',
}


def _config():
    return yaml.safe_load(CONFIG_FILE.read_text(encoding='utf-8'))


def test_controller_types_are_official_plugins():
    """Controller manager must load the selected upstream plugins."""
    parameters = _config()['controller_manager']['ros__parameters']

    assert parameters['enforce_command_limits'] is True
    assert parameters['joint_state_broadcaster']['type'] == (
        'joint_state_broadcaster/JointStateBroadcaster'
    )
    assert parameters['mecanum_drive_controller']['type'] == (
        'mecanum_drive_controller/MecanumDriveController'
    )


def test_mecanum_geometry_matches_the_description_baseline():
    """Controller geometry must match the reviewed CAD-derived values."""
    parameters = _config()['mecanum_drive_controller']['ros__parameters']
    kinematics = parameters['kinematics']

    assert kinematics['wheels_radius'] == 0.048
    assert kinematics['sum_of_robot_center_projection_on_X_Y_axis'] == 0.50056


def test_wheel_mapping_and_frames_match_the_contract():
    """Wheel names and odometry frames must remain explicit."""
    parameters = _config()['mecanum_drive_controller']['ros__parameters']

    for parameter, joint in WHEEL_PARAMETERS.items():
        assert parameters[parameter] == joint

    assert parameters['base_frame_id'] == 'base_footprint'
    assert parameters['odom_frame_id'] == 'odom'
    assert parameters['enable_odom_tf'] is True
    assert parameters['tf_frame_prefix_enable'] is False


def test_reference_timeout_is_nonzero():
    """A stale velocity reference must be reset by the controller."""
    parameters = _config()['mecanum_drive_controller']['ros__parameters']

    assert parameters['reference_timeout'] > 0.0
