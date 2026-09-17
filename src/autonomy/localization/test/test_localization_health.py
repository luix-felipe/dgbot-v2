"""Contracts for the independent freshness monitor, without launching DDS."""

from pathlib import Path

import yaml


ROOT = Path(__file__).parents[1]


def test_health_configuration_uses_the_production_inputs():
    config = yaml.safe_load((ROOT / 'config' / 'health.yaml').read_text())
    parameters = config['localization_health_monitor']['ros__parameters']
    assert parameters['odometry_topic'] == '/odom/raw'
    assert parameters['imu_topic'] == '/imu/data'
    assert parameters['filtered_topic'] == '/odometry/filtered'
    assert parameters['max_message_age'] == 0.3
    assert parameters['max_wall_age'] == 1.0
    assert parameters['check_rate_hz'] == 10.0


def test_health_monitor_is_observational_and_not_a_command_source():
    source = (ROOT / 'src' / 'localization_health_monitor.cpp').read_text()
    assert '/localization/healthy' in source
    assert '/diagnostics' in source
    assert 'cmd_vel' not in source
    assert 'create_wall_timer' in source
    assert 'SensorDataQoS' in source
    assert 'transient_local' in source


def test_sim_launch_keeps_monitoring_when_the_ekf_is_test_managed():
    source = (ROOT / 'launch' / 'localization_sim.launch.py').read_text()
    assert "IfCondition(LaunchConfiguration('launch_ekf'))" in source
    assert "executable='localization_health_monitor'" in source
