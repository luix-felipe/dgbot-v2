"""Fail-closed offline composition policy, not a physical sensor driver.

Fixture/replay require an explicit local DDS domain and the same advisory lock
as robot bringup. This prevents accidental profile overlap, not hostile peers.
"""

import fcntl
import hashlib
import math
import os
from pathlib import Path
import socket
import tempfile
import time

import yaml


TOPICS = {
    '/scan': 'sensor_msgs/msg/LaserScan',
    '/imu/data': 'sensor_msgs/msg/Imu',
    '/camera/color/image_raw': 'sensor_msgs/msg/Image',
    '/camera/depth/image_rect_raw': 'sensor_msgs/msg/Image',
    '/camera/color/camera_info': 'sensor_msgs/msg/CameraInfo',
    '/camera/depth/camera_info': 'sensor_msgs/msg/CameraInfo',
    '/tf_static': 'tf2_msgs/msg/TFMessage',
}
_locks = []


def reject_physical(_context=None):
    raise RuntimeError(
        'real_sensors blocked: OLEI LR-1BS5H / RealSense D455 identified, but '
        '14A manuals/protocol, versions/profiles, IMU, calibration and torque-isolated '
        'bench approval are pending; physical drivers are not implemented. '
        'Offline fixture/replay is not a fallback or physical acceptance.')


def load_policy(filename):
    path = Path(filename)
    if not path.is_file() or path.stat().st_size > 65536:
        raise RuntimeError('An existing bounded offline policy file is required')
    document = yaml.safe_load(path.read_text())
    key = '/**/sensors_health_monitor'
    if not isinstance(document, dict) or set(document) != {key} or \
            not isinstance(document[key], dict) or set(document[key]) != {'ros__parameters'}:
        raise RuntimeError('Invalid offline policy structure')
    params = document[key]['ros__parameters']
    numeric = {'max_acquisition_age', 'max_arrival_gap', 'future_tolerance',
               'min_rate_hz', 'max_rate_hz', 'min_scan_coverage', 'min_depth_coverage',
               'depth_min_m', 'depth_max_m'}
    sizes = {'scan_samples', 'image_width', 'image_height', 'max_image_bytes'}
    fixed = {'source_mode', 'calibration_id', 'use_sim_time', 'color_encoding', 'depth_encoding'}
    if not isinstance(params, dict) or set(params) != numeric | sizes | fixed or \
            params['source_mode'] != 'fixture' or params['calibration_id'] != 'synthetic-v1' or \
            params['use_sim_time'] is not False:
        raise RuntimeError('Explicit synthetic fixture policy required; no physical fallback')
    for name in numeric:
        value = params[name]
        if isinstance(value, bool) or not isinstance(value, (int, float)) or \
                not math.isfinite(value) or value <= 0:
            raise RuntimeError(f'Invalid offline parameter: {name}')
        params[name] = float(value)
    for name in sizes:
        if type(params[name]) is not int or params[name] <= 0:
            raise RuntimeError(f'Invalid positive size: {name}')
    if not 2 <= params['scan_samples'] <= 16384 or \
            max(params['image_width'], params['image_height']) > 4096 or \
            params['max_image_bytes'] > 64*1024*1024 or \
            params['min_rate_hz'] >= params['max_rate_hz'] or \
            params['depth_min_m'] >= params['depth_max_m'] or \
            max(params['min_scan_coverage'], params['min_depth_coverage']) > 1 or \
            params['color_encoding'] not in ('rgb8', 'bgr8', 'mono8') or \
            params['depth_encoding'] not in ('16UC1', '32FC1'):
        raise RuntimeError('Unsupported or unbounded offline profile')
    return params


def validate_graph(nodes, published_topics):
    forbidden = {'system_supervisor', 'controller_manager', 'command_safety',
                 'robot_state_publisher', 'ekf_filter_node', 'amcl', 'slam_toolbox',
                 'plc_monitor', 'plc_mock_server', 'sensors_health_monitor',
                 'offline_navigation_guard', 'offline_mission_runner'}
    topics = {'/clock', '/cmd_vel/safe', '/robot_description', '/joint_states',
              '/odom/raw', '/tf', '/tf_static', '/sensors/offline/status',
              '/sensors/replay/status'} | set(TOPICS)
    topics |= {prefix+name for prefix in ('/sensors/offline', '/sensors/replay') for name in TOPICS}
    topics |= {'/autonomy/offline/'+name for name in
               ('status', 'ready', 'evidence', 'intent', 'approved_intent', 'mission/lease')}
    if forbidden.intersection(nodes) or topics.intersection(published_topics):
        raise RuntimeError('Sensor bench requires an isolated graph without robot/live sensor authorities')


def lock_profile():
    domain = os.environ.get('ROS_DOMAIN_ID', '')
    if not domain.isdigit() or not 1 <= int(domain) <= 232 or \
            os.environ.get('ROS_AUTOMATIC_DISCOVERY_RANGE') != 'LOCALHOST' or \
            os.environ.get('ROS_LOCALHOST_ONLY') not in (None, ''):
        raise RuntimeError('Set an explicit ROS_DOMAIN_ID=1..232 and ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST; unset ROS_LOCALHOST_ONLY')
    path = Path(tempfile.gettempdir()) / f'dgbot_bringup_{os.getuid()}_{int(domain)}.lock'
    descriptor = path.open('a')
    try:
        fcntl.flock(descriptor.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError as error:
        descriptor.close()
        raise RuntimeError('Sensor bench domain already occupied by another profile') from error
    _locks.append(descriptor)


def validate_empty_graph(nodes, published_topics, own_name):
    """Motion gates require an empty graph, including unknown authorities."""
    if list(nodes) != [own_name] or \
            set(published_topics) - {'/rosout', '/parameter_events'}:
        raise RuntimeError('Motion gate requires an empty local DDS graph')


def preflight(*, require_empty=False):
    # Some DDS implementations log EPERM yet leave an empty-looking graph.
    # Refuse that condition instead of mistaking failed discovery for isolation.
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.bind(('127.0.0.1', 0))
    except OSError as error:
        raise RuntimeError('Local DDS sockets unavailable; graph isolation cannot be verified') from error
    lock_profile()
    import rclpy
    from rclpy.executors import SingleThreadedExecutor
    context = rclpy.context.Context()
    rclpy.init(args=[], context=context)
    node = rclpy.create_node('_sensor_bench_preflight', context=context, use_global_arguments=False)
    executor = SingleThreadedExecutor(context=context)
    executor.add_node(node)
    try:
        deadline = time.monotonic() + 3.0
        while time.monotonic() < deadline:
            executor.spin_once(timeout_sec=0.05)
        published = {name for name, _ in node.get_topic_names_and_types()
                     if node.get_publishers_info_by_topic(name)}
        validate_graph(node.get_node_names(), published)
        if require_empty:
            validate_empty_graph(node.get_node_names(), published, node.get_name())
    finally:
        executor.shutdown()
        node.destroy_node()
        rclpy.shutdown(context=context)


def replay_arguments(directory, qos_file):
    """Validate a small synthetic bag and return a constrained CLI argument vector.

    No arbitrary rosbag options, service replay, loop, commands or TF from the
    mobile base. Hashes bind metadata/storage to the fixture manifest, not to a
    physical calibration or a trustworthy hardware identity.
    """
    root = Path(directory).resolve()
    if not root.is_dir():
        raise RuntimeError('An existing synthetic bag directory is required')
    documents = []
    for name in ('fixture-manifest.yaml', 'metadata.yaml'):
        path = root / name
        if not path.is_file() or path.is_symlink() or path.stat().st_size > 65536:
            raise RuntimeError('Missing or unbounded synthetic bag manifest/metadata')
        documents.append(yaml.safe_load(path.read_text()))
    manifest, document = documents
    if not isinstance(manifest, dict) or set(manifest) != {'kind', 'calibration_id', 'sha256'} or \
            manifest['kind'] != 'synthetic' or manifest['calibration_id'] != 'synthetic-v1' or \
            not isinstance(manifest['sha256'], dict):
        raise RuntimeError('Replay requires synthetic-v1 fixture provenance; physical bags await 14A')
    if not isinstance(document, dict) or not isinstance(document.get('rosbag2_bagfile_information'), dict):
        raise RuntimeError('Invalid bag metadata')
    info = document['rosbag2_bagfile_information']
    files = info.get('relative_file_paths', [])
    duration_info = info.get('duration')
    if not isinstance(duration_info, dict):
        raise RuntimeError('Bag duration metadata missing')
    duration = duration_info.get('nanoseconds', 0)
    if info.get('storage_identifier') != 'sqlite3' or not isinstance(files, list) or \
            not 1 <= len(files) <= 16 or type(duration) is not int or not 0 < duration <= 120_000_000_000:
        raise RuntimeError('Unsupported bag storage, file count or duration')
    if any(not isinstance(name, str) or not name.endswith('.db3') or Path(name).name != name for name in files):
        raise RuntimeError('Bag storage paths must be local plain .db3 filenames')
    if set(manifest['sha256']) != {'metadata.yaml', *files} or len(set(files)) != len(files):
        raise RuntimeError('Fixture hashes must cover exactly metadata and storage files')
    total = 0
    for name, expected in manifest['sha256'].items():
        path = root / name
        if not path.is_file() or path.is_symlink():
            raise RuntimeError('Missing/symlinked bag storage')
        total += path.stat().st_size
        if total > 256*1024*1024:
            raise RuntimeError('Synthetic replay exceeds bounded storage budget')
        with path.open('rb') as stream:
            digest = hashlib.file_digest(stream, 'sha256').hexdigest()
        if digest != expected:
            raise RuntimeError('Synthetic bag hash mismatch')
    entries = info.get('topics_with_message_count')
    if not isinstance(entries, list) or len(entries) != len(TOPICS):
        raise RuntimeError('Replay requires exactly the bounded sensor-only topic set')
    seen = {}
    for entry in entries:
        if not isinstance(entry, dict) or not isinstance(entry.get('topic_metadata'), dict):
            raise RuntimeError('Malformed replay topic metadata')
        metadata = entry['topic_metadata']
        name = metadata.get('name')
        count = entry.get('message_count', 0)
        if name not in TOPICS or metadata.get('type') != TOPICS[name] or \
                metadata.get('serialization_format') != 'cdr' or \
                type(count) is not int or not 0 < count <= 20000 or name in seen:
            raise RuntimeError('Replay topic/type/count is outside the sensor-only allowlist')
        seen[name] = count
    if set(seen) != set(TOPICS):
        raise RuntimeError('Incomplete synthetic sensor bag')
    if not Path(qos_file).is_file():
        raise RuntimeError('Replay QoS policy missing')
    return ['ros2', 'bag', 'play', str(root), '--clock', '100', '--delay', '2',
            '--read-ahead-queue-size', '100', '--disable-keyboard-controls',
            '--qos-profile-overrides-path', str(qos_file), '--topics', *TOPICS,
            '--remap', *(f'{name}:=/sensors/replay{name}' for name in TOPICS)]
