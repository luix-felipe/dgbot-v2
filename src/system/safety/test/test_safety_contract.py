"""Static Sprint 10 contracts; the DDS fault gate is opt-in."""

import ast
from pathlib import Path
import re
import xml.etree.ElementTree as ET

import yaml


ROOT = Path(__file__).parents[1]


def test_configuration_is_fail_closed_and_bounded():
    params = yaml.safe_load((ROOT / 'config/safety.yaml').read_text())[
        'command_safety']['ros__parameters']
    assert params['allow_test_source'] is False
    assert params['output_rate_hz'] >= 20.0
    assert params['wall_timeout'] <= 0.35
    assert params['nav_timeout'] <= 0.30
    assert params['teleop_timeout'] <= 0.25
    assert params['test_timeout'] <= 0.25
    assert params['teleop_priority'] > params['nav_priority']
    assert params['test_priority'] > params['teleop_priority']
    assert params['max_linear_speed'] == 0.20
    assert params['max_angular_speed'] == 0.50
    assert params['command_frame_id'] == 'base_footprint'


def test_node_owns_safe_output_and_has_distinct_inputs():
    source = (ROOT / 'src/command_safety.cpp').read_text()
    for topic in ('/cmd_vel/nav', '/cmd_vel/teleop', '/cmd_vel/test'):
        assert topic in source
    assert source.count('create_publisher<TwistStamped>') == 1
    assert '"/cmd_vel/safe"' in source
    assert '"/safety/estop"' in source
    assert '"/safety/reset"' in source
    assert '"/safety/set_enabled"' in source
    assert 'get_publishers_info_by_topic("/cmd_vel/safe")' in source
    assert 'clear_commands()' in source
    assert 'estop_latched_' in source
    assert 'clock_stalled_' in source
    assert 'update_clock_watchdog' in source


def test_launch_is_python_and_exposes_no_topic_remap_bypass():
    launch = (ROOT / 'launch/safety.launch.py').read_text()
    ast.parse(launch)
    assert "package='dgbot_safety'" in launch
    assert "executable='command_safety'" in launch
    assert 'allow_test_source' in launch
    assert 'require_estop_heartbeat' in launch
    assert 'remappings=' not in launch


def test_manifest_uses_only_standard_interfaces():
    root = ET.parse(ROOT / 'package.xml').getroot()
    dependencies = {node.text for node in root.findall('depend')}
    assert {'diagnostic_msgs', 'geometry_msgs', 'rclcpp', 'std_msgs', 'std_srvs'} <= dependencies
    assert 'dgbot_interfaces' not in dependencies


def test_repository_has_no_production_safe_output_bypass():
    repository = ROOT.parents[2]
    allowed = {
        ROOT / 'src/command_safety.cpp',
        ROOT / 'validation/test_safety_runtime.py',
    }
    offenders = []
    publisher_pattern = re.compile(
        r'create_publisher(?:<[^>]+>)?\s*\(\s*["\']/cmd_vel/safe["\']', re.MULTILINE)
    for suffix in ('*.cpp', '*.py'):
        for path in repository.glob(f'src/**/{suffix}'):
            if path in allowed:
                continue
            if 'test' in path.parts or 'validation' in path.parts:
                continue
            source = path.read_text()
            if publisher_pattern.search(source):
                offenders.append(str(path.relative_to(repository)))
    assert offenders == [], f'direct /cmd_vel/safe publishers: {offenders}'
