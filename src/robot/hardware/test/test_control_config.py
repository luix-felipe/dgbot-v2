"""Tests for the DGBOT controller manager configuration."""

from pathlib import Path

import yaml


PACKAGE_ROOT = Path(__file__).parents[1]
CONFIG_FILE = PACKAGE_ROOT / 'config' / 'controllers.yaml'
VALIDATION_FILE = PACKAGE_ROOT / 'config' / 'motion_validation.yaml'
BRIDGE_FILE = PACKAGE_ROOT / 'config' / 'motion_validation_bridge.yaml'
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

    assert kinematics['wheels_radius'] == 0.0475
    assert kinematics['sum_of_robot_center_projection_on_X_Y_axis'] == 0.500551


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


def test_wheel_odometry_covariances_are_explicit_and_planar():
    """The initial wheel-only uncertainty must not use implicit zeroes."""
    parameters = _config()['mecanum_drive_controller']['ros__parameters']

    for name in ('pose_covariance_diagonal', 'twist_covariance_diagonal'):
        covariance = parameters[name]
        assert len(covariance) == 6
        assert all(value > 0.0 for value in covariance)
        assert covariance[2:5] == [1000000.0, 1000000.0, 1000000.0]

    assert parameters['pose_covariance_diagonal'][1] > (
        parameters['pose_covariance_diagonal'][0]
    )
    assert parameters['twist_covariance_diagonal'][1] > (
        parameters['twist_covariance_diagonal'][0]
    )


def test_validation_profile_is_safe_by_default_and_has_fixed_limits():
    """Loading the YAML alone must never authorize motion."""
    parameters = yaml.safe_load(
        VALIDATION_FILE.read_text(encoding='utf-8')
    )['motion_validator']['ros__parameters']

    assert parameters['run_validation'] is False
    assert parameters['include_diagonals'] is False
    assert parameters['include_combined'] is False
    assert parameters['command_frame_id'] == 'base_footprint'
    assert parameters['base_frame_id'] == 'base_footprint'
    assert parameters['repeat_count'] == 2
    assert parameters['linear_speed'] == 0.10
    assert parameters['angular_speed'] == 0.25
    assert parameters['max_linear_error'] == 0.03
    assert parameters['max_angular_error'] == 0.08
    assert parameters['max_stop_time'] == 0.50


def test_ground_truth_bridge_is_unidirectional_and_isolated():
    """Ground truth is an observer and must not become another TF authority."""
    bridges = yaml.safe_load(BRIDGE_FILE.read_text(encoding='utf-8'))

    assert bridges == [{
        'ros_topic_name': '/ground_truth/odom',
        'gz_topic_name': '/model/dgbot/ground_truth',
        'ros_type_name': 'nav_msgs/msg/Odometry',
        'gz_type_name': 'gz.msgs.Odometry',
        'direction': 'GZ_TO_ROS',
        'lazy': False,
    }]
