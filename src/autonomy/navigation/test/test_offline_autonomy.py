"""Policy/isolation contracts without ROS nodes or a physical backend."""
from pathlib import Path
import pytest
import yaml
from dgbot_navigation.offline import load_policy, reject_physical_autonomy
from dgbot_sensors.bench import validate_graph

ROOT = Path(__file__).parents[1]


def test_explicit_fixture_policy():
    policy = load_policy(ROOT/'config/offline_autonomy.yaml')
    assert all(p['source_mode'] == 'fixture' and p['use_sim_time'] is False for p in policy.values())


@pytest.mark.parametrize('node,key,value', [
    ('offline_navigation_guard', 'source_mode', 'real'),
    ('offline_navigation_guard', 'profile_id', 'physical-v1'),
    ('offline_navigation_guard', 'use_sim_time', True),
    ('offline_navigation_guard', 'lease_timeout', 0),
    ('offline_navigation_guard', 'future_tolerance', 1.0),
    ('offline_navigation_guard', 'max_linear_speed', float('nan')),
    ('offline_navigation_guard', 'command_timeout', True),
    ('offline_navigation_guard', 'unknown', 1),
    ('offline_mission_runner', 'goal_timeout', -1),
    ('offline_mission_runner', 'goal_timeout', 70),
    ('offline_mission_runner', 'mission_timeout', 1),
    ('offline_mission_runner', 'ready_timeout', 99),
])
def test_invalid_policy_fails_before_launch(tmp_path, node, key, value):
    policy = load_policy(ROOT/'config/offline_autonomy.yaml')
    policy[node][key] = value
    path = tmp_path/'policy.yaml'; path.write_text(yaml.safe_dump(policy))
    with pytest.raises(RuntimeError):
        load_policy(path)


@pytest.mark.parametrize('mode', ['localization', 'mapping', 'navigation', 'mission'])
def test_physical_profiles_are_explicitly_blocked(mode):
    with pytest.raises(RuntimeError, match='blocked'):
        reject_physical_autonomy(mode=mode)
    source = (ROOT.parents[2]/'src/system/bringup/launch'/f'{mode}_real.launch.py').read_text()
    assert 'reject_physical_autonomy' in source
    assert 'Node(' not in source and 'ExecuteProcess' not in source


@pytest.mark.parametrize('topic', ['status', 'ready', 'evidence', 'intent', 'approved_intent', 'mission/lease'])
def test_offline_graph_cannot_overlap(topic):
    with pytest.raises(RuntimeError):
        validate_graph([], ['/autonomy/offline/'+topic])


def test_simulation_guards_are_not_removed():
    assert 'requires backend=sim' in (ROOT/'src/sim_command_gate.cpp').read_text()
    assert 'simulation-only' in (ROOT/'src/mission_runner.cpp').read_text()


def test_offline_nodes_cannot_publish_into_robot_or_actuator_services():
    for path in (ROOT/'src/offline_navigation_guard.cpp', ROOT/'src/offline_mission_runner.cpp'):
        source = path.read_text()
        for forbidden in ('"/cmd_vel', '"/system/', '"/drive/', '"/safety/', '"/navigate_to_pose"'):
            assert forbidden not in source
    launch = (ROOT/'launch/autonomy_offline.launch.py').read_text()
    assert '/autonomy/offline' in launch
    assert 'source_mode' not in launch  # Policy is loaded, not silently synthesized.
