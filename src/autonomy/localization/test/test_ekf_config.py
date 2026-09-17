"""Contract tests for the planar DGBOT EKF configuration."""

from pathlib import Path

import yaml


PACKAGE_ROOT = Path(__file__).parents[1]
CONFIG_FILE = PACKAGE_ROOT / 'config' / 'ekf.yaml'


def _parameters():
    config = yaml.safe_load(CONFIG_FILE.read_text(encoding='utf-8'))
    return config['ekf_filter_node']['ros__parameters']


def test_ekf_owns_the_local_continuous_transform():
    parameters = _parameters()

    assert parameters['two_d_mode'] is True
    assert parameters['publish_tf'] is True
    assert parameters['world_frame'] == 'odom'
    assert parameters['odom_frame'] == 'odom'
    assert parameters['base_link_frame'] == 'base_footprint'


def test_wheel_odometry_only_fuses_holonomic_planar_velocity():
    parameters = _parameters()
    expected = [False] * 15
    expected[6] = True   # vx
    expected[7] = True   # vy

    assert parameters['odom0'] == '/odom/raw'
    assert parameters['odom0_config'] == expected
    assert parameters['odom0_differential'] is False
    assert parameters['odom0_relative'] is False


def test_imu_only_fuses_yaw_rate():
    parameters = _parameters()
    expected = [False] * 15
    expected[11] = True  # angular velocity around Z

    assert parameters['imu0'] == '/imu/data'
    assert parameters['imu0_config'] == expected
    assert parameters['imu0_differential'] is False
    assert parameters['imu0_remove_gravitational_acceleration'] is False


def test_control_prediction_is_planar_stamped_and_matches_watchdog():
    parameters = _parameters()
    assert parameters['use_control'] is True
    assert parameters['stamped_control'] is True
    assert parameters['control_timeout'] == 0.5
    assert parameters['control_config'] == [True, True, False, False, False, True]
    for name in ('acceleration_limits', 'deceleration_limits',
                 'acceleration_gains', 'deceleration_gains'):
        assert len(parameters[name]) == 6
        assert all(parameters[name][i] > 0 for i in (0, 1, 5))
        assert all(parameters[name][i] == 0 for i in (2, 3, 4))


def test_timing_and_covariance_baselines_are_explicit():
    parameters = _parameters()

    assert parameters['frequency'] == 30.0
    assert parameters['sensor_timeout'] == 0.2
    assert parameters['print_diagnostics'] is True
    assert len(parameters['process_noise_covariance']) == 15
    assert len(parameters['initial_estimate_covariance']) == 15
    assert all(value > 0.0 for value in parameters['process_noise_covariance'])
    assert all(value > 0.0 for value in parameters['initial_estimate_covariance'])
    assert parameters['process_noise_covariance'][7] > parameters['process_noise_covariance'][6]
