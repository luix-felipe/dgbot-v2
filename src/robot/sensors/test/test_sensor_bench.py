"""Policy/launch/replay contracts without devices, sockets or driver imports."""

import hashlib
from pathlib import Path

import pytest
import yaml

from dgbot_sensors.bench import TOPICS, load_policy, lock_profile, reject_physical, replay_arguments, validate_graph

ROOT = Path(__file__).parents[1]
REPO = ROOT.parents[2]


def test_fixture_policy_is_not_a_physical_profile():
    params = load_policy(ROOT/'config/offline_health.yaml')
    assert params['source_mode'] == 'fixture'
    assert params['calibration_id'] == 'synthetic-v1'
    assert params['use_sim_time'] is False


@pytest.mark.parametrize('change', [
    {'source_mode': 'physical'}, {'calibration_id': 'D455'}, {'use_sim_time': True},
    {'max_acquisition_age': float('nan')}, {'max_arrival_gap': -1},
    {'min_rate_hz': True}, {'scan_samples': 0}, {'image_width': 99999},
    {'image_height': False}, {'max_image_bytes': 1000000000},
    {'depth_encoding': 'rgb8'}, {'color_encoding': '32FC1'},
    {'min_depth_coverage': 2.0}, {'min_rate_hz': 300.0}, {'depth_min_m': 99},
    {'unknown': 1},
])
def test_invalid_policy_is_rejected_before_process_creation(tmp_path, change):
    document = yaml.safe_load((ROOT/'config/offline_health.yaml').read_text())
    document['/**/sensors_health_monitor']['ros__parameters'].update(change)
    path = tmp_path/'policy.yaml'; path.write_text(yaml.safe_dump(document))
    with pytest.raises(RuntimeError):
        load_policy(path)


def test_missing_policy_and_incomplete_gates_fail_closed(tmp_path):
    with pytest.raises(RuntimeError):
        load_policy(tmp_path/'missing.yaml')
    with pytest.raises(RuntimeError, match='real_sensors blocked'):
        reject_physical()


@pytest.mark.parametrize('node', ['controller_manager', 'command_safety', 'plc_monitor', 'sensors_health_monitor'])
def test_competing_node_is_rejected(node):
    with pytest.raises(RuntimeError, match='isolated graph'):
        validate_graph([node], [])


@pytest.mark.parametrize('topic', ['/clock', '/scan', '/cmd_vel/safe', '/tf_static',
                                  '/sensors/replay/status', '/sensors/offline/imu/data'])
def test_competing_topic_is_rejected(topic):
    with pytest.raises(RuntimeError, match='isolated graph'):
        validate_graph([], [topic])


def test_empty_graph_is_not_inferred_to_be_physically_safe():
    validate_graph([], [])
    source = (ROOT/'src/sensors_health_monitor.cpp').read_text()
    assert 'physical_release' in source
    assert 'SetBool' not in source
    assert 'create_client' not in source
    assert 'cmd_vel' not in source


@pytest.mark.parametrize('domain,discovery', [('', ''), ('0', 'LOCALHOST'), ('233', 'LOCALHOST'), ('71', '')])
def test_explicit_isolated_environment_required(monkeypatch, domain, discovery):
    monkeypatch.setenv('ROS_DOMAIN_ID', domain)
    monkeypatch.setenv('ROS_AUTOMATIC_DISCOVERY_RANGE', discovery)
    with pytest.raises(RuntimeError, match='explicit ROS_DOMAIN_ID'):
        lock_profile()


def make_bag(tmp_path, mutate=None):
    root = tmp_path/'bag'; root.mkdir()
    (root/'fixture.db3').write_bytes(b'not-opened-by-policy-test')
    info = {
        'storage_identifier': 'sqlite3', 'relative_file_paths': ['fixture.db3'],
        'duration': {'nanoseconds': 3_000_000_000},
        'topics_with_message_count': [
            {'topic_metadata': {'name': name, 'type': typename, 'serialization_format': 'cdr'},
             'message_count': 2} for name, typename in TOPICS.items()],
    }
    if mutate:
        mutate(info)
    (root/'metadata.yaml').write_text(yaml.safe_dump({'rosbag2_bagfile_information': info}))
    hashes = {name: hashlib.sha256((root/name).read_bytes()).hexdigest()
              for name in ('metadata.yaml', 'fixture.db3')}
    (root/'fixture-manifest.yaml').write_text(yaml.safe_dump({
        'kind': 'synthetic', 'calibration_id': 'synthetic-v1', 'sha256': hashes}))
    return root


def test_replay_is_sensor_only_namespaced_without_services_or_loop(tmp_path):
    command = replay_arguments(make_bag(tmp_path), ROOT/'config/replay_qos.yaml')
    assert '--clock' in command
    assert '--publish-service-requests' not in command
    assert '--loop' not in command
    for name in TOPICS:
        assert f'{name}:=/sensors/replay{name}' in command


@pytest.mark.parametrize('mutation', [
    lambda info: info.update(storage_identifier='unknown'),
    lambda info: info.update(duration={'nanoseconds': 999_000_000_000}),
    lambda info: info.update(duration=None),
    lambda info: info.update(topics_with_message_count=None),
    lambda info: info['topics_with_message_count'].__setitem__(0, None),
    lambda info: info.update(relative_file_paths=['../outside.db3']),
    lambda info: info['topics_with_message_count'].pop(),
    lambda info: info['topics_with_message_count'][0]['topic_metadata'].update(name='/cmd_vel/safe'),
    lambda info: info['topics_with_message_count'][0]['topic_metadata'].update(type='std_msgs/msg/String'),
    lambda info: info['topics_with_message_count'][0].update(message_count=0),
    lambda info: info['topics_with_message_count'][0]['topic_metadata'].update(name='/safety/reset/_service_event'),
])
def test_replay_rejects_unsafe_or_incomplete_metadata(tmp_path, mutation):
    with pytest.raises(RuntimeError):
        replay_arguments(make_bag(tmp_path, mutation), ROOT/'config/replay_qos.yaml')


def test_replay_requires_hash_bound_provenance(tmp_path):
    root = make_bag(tmp_path)
    (root/'fixture.db3').write_bytes(b'changed')
    with pytest.raises(RuntimeError, match='hash mismatch'):
        replay_arguments(root, ROOT/'config/replay_qos.yaml')


def test_physical_gate_has_no_driver_or_fallback_composition():
    source = (REPO/'src/system/bringup/launch/real_sensors.launch.py').read_text()
    assert 'reject_physical' in source
    for name in ('Node(', 'IncludeLaunchDescription', 'ExecuteProcess', 'mock', 'Gazebo'):
        assert name not in source


def test_replay_static_tf_qos_is_persistent():
    qos = yaml.safe_load((ROOT/'config/replay_qos.yaml').read_text())
    assert set(qos) == set(TOPICS)
    assert qos['/tf_static']['durability'] == 'transient_local'
    assert qos['/tf_static']['reliability'] == 'reliable'
