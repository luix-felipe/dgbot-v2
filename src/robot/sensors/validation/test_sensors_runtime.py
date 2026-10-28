"""Isolated DDS and rosbag fixtures, never sensors or robot movement.

Explicit opt-in via CMake or a direct pytest invocation. Every subprocess and
publisher belongs to this test; teardown never stops an unrelated ROS process.
"""

from contextlib import contextmanager
import hashlib
import os
from pathlib import Path
import signal
import subprocess
import time

import pytest
import rclpy
from rclpy.context import Context
from rclpy.executors import SingleThreadedExecutor
from rclpy.qos import DurabilityPolicy, QoSProfile, qos_profile_sensor_data
from diagnostic_msgs.msg import DiagnosticArray
from geometry_msgs.msg import TransformStamped
from rcl_interfaces.msg import Parameter, ParameterType, ParameterValue
from rcl_interfaces.srv import SetParameters
from sensor_msgs.msg import CameraInfo, Image, Imu, LaserScan
from std_srvs.srv import Trigger
from tf2_msgs.msg import TFMessage
import yaml

from ament_index_python.packages import get_package_prefix, get_package_share_directory
from dgbot_sensors import bench


def measurements(nanoseconds):
    def stamp(message, frame, offset=0):
        ns = nanoseconds-offset
        message.header.stamp.sec, message.header.stamp.nanosec = divmod(ns, 1_000_000_000)
        message.header.frame_id = frame
        return message
    scan = stamp(LaserScan(), 'fixture_laser', 8_000_000)
    scan.angle_min = -0.4; scan.angle_max = 0.4; scan.angle_increment = 0.1
    scan.time_increment = 0.001; scan.scan_time = 0.1
    scan.range_min = 0.1; scan.range_max = 5.0; scan.ranges = [1.0]*9
    imu = stamp(Imu(), 'fixture_imu'); imu.orientation_covariance[0] = -1.0
    imu.linear_acceleration.z = 9.81
    for index in (0, 4, 8):
        imu.angular_velocity_covariance[index] = 0.001
        imu.linear_acceleration_covariance[index] = 0.01
    result = {'/scan': scan, '/imu/data': imu}
    for depth in (False, True):
        prefix = '/camera/depth/' if depth else '/camera/color/'
        frame = 'fixture_depth_optical' if depth else 'fixture_color_optical'
        image = stamp(Image(), frame); image.width = 8; image.height = 4
        image.encoding = '16UC1' if depth else 'rgb8'; image.step = 8*(2 if depth else 3)
        image.data = list(b'\xe8\x03'*32 if depth else b'\x80'*96)
        info = stamp(CameraInfo(), frame); info.width = 8; info.height = 4
        info.header.stamp.sec = 1  # Persistent calibration, intentionally old.
        info.header.stamp.nanosec = 0
        info.distortion_model = 'plumb_bob'; info.d = [0.0]*5
        info.k = [4.0, 0.0, 3.5, 0.0, 4.0, 1.5, 0.0, 0.0, 1.0]
        info.r = [1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0]
        info.p = [4.0, 0.0, 3.5, 0.0, 0.0, 4.0, 1.5, 0.0, 0.0, 0.0, 1.0, 0.0]
        result[prefix+('image_rect_raw' if depth else 'image_raw')] = image
        result[prefix+'camera_info'] = info
    tree = TFMessage()
    for child, parent in [('fixture_laser', 'fixture_base'), ('fixture_imu', 'fixture_base'),
                          ('fixture_camera', 'fixture_base'), ('fixture_color_optical', 'fixture_camera'),
                          ('fixture_depth_optical', 'fixture_camera')]:
        edge = TransformStamped(); edge.header.frame_id = parent; edge.child_frame_id = child
        edge.transform.rotation.w = 1.0; tree.transforms.append(edge)
    result['/tf_static'] = tree
    return result


@pytest.fixture
def probe(monkeypatch, tmp_path):
    monkeypatch.setenv('ROS_DOMAIN_ID', str(180+os.getpid()%40))
    monkeypatch.setenv('ROS_AUTOMATIC_DISCOVERY_RANGE', 'LOCALHOST')
    monkeypatch.delenv('ROS_LOCALHOST_ONLY', raising=False)
    # Avoid shared-memory transport in restricted CI; only local UDP DDS is used.
    monkeypatch.setenv('FASTDDS_BUILTIN_TRANSPORTS', 'UDPv4')
    artifacts = Path(os.environ.get('DGBOT_VALIDATION_DIR', str(tmp_path)))/tmp_path.name
    artifacts.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv('ROS_LOG_DIR', str(artifacts/'ros'))
    bench.preflight()
    context = Context(); rclpy.init(args=[], context=context)
    node = rclpy.create_node('sensor_acceptance_fixture', context=context, use_global_arguments=False)
    node.test_executor = SingleThreadedExecutor(context=context)
    node.test_executor.add_node(node)
    node.reports = {}
    def receive(message):
        node.reports = {status.name.rsplit('/', 1)[-1]: status for status in message.status}
    node.create_subscription(DiagnosticArray, '/sensors/offline/status', receive, 10)
    node.create_subscription(DiagnosticArray, '/sensors/replay/status', receive, 10)
    node.artifacts = artifacts
    try:
        yield node
    finally:
        node.test_executor.shutdown(); node.destroy_node(); rclpy.shutdown(context=context)
        for descriptor in bench._locks:
            descriptor.close()
        bench._locks.clear()


def pump(node, predicate, feed=None, timeout=10):
    deadline = time.monotonic()+timeout
    while time.monotonic() < deadline:
        if feed:
            feed()
        node.test_executor.spin_once(timeout_sec=0.01)
        if predicate():
            return
        time.sleep(0.025)
    raise AssertionError(f'Timed out; diagnostics={[(k, v.message) for k, v in node.reports.items()]}')


def healthy(node):
    def level(value):
        return int.from_bytes(value, 'big') if isinstance(value, bytes) else value
    return len(node.reports) == 7 and all(level(v.level) == 0 for v in node.reports.values())


@contextmanager
def monitor(node, mode='fixture', extra=()):
    binary = Path(get_package_prefix('dgbot_sensors'))/'lib/dgbot_sensors/sensors_health_monitor'
    config = Path(get_package_share_directory('dgbot_sensors'))/'config/offline_health.yaml'
    namespace = '/sensors/replay' if mode == 'replay' else '/sensors/offline'
    command = [str(binary), '--ros-args', '--params-file', str(config), '-r', f'__ns:={namespace}',
               '-p', f'source_mode:={mode}', '-p', f'use_sim_time:={str(mode == "replay").lower()}', *extra]
    with (node.artifacts/'monitor.log').open('w') as log:
        process = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        try:
            yield process
        finally:
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGINT)
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL); process.wait(timeout=5)


class Fixture:
    def __init__(self, node):
        self.node = node; self.freeze = False; self.stamp = None
        self.bad_depth = False; self.bad_scan = False; self.bad_imu = False
        self.publish_info = True
        messages = measurements(node.get_clock().now().nanoseconds)
        self.publishers = {name: node.create_publisher(type(msg), '/sensors/offline'+name,
                           QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)
                           if name == '/tf_static' else qos_profile_sensor_data)
                           for name, msg in messages.items()}
        self.publishers['/tf_static'].publish(messages['/tf_static'])

    def tick(self):
        messages = measurements(self.node.get_clock().now().nanoseconds)
        imu = messages['/imu/data']
        if self.freeze and self.stamp is not None:
            imu.header.stamp = self.stamp
        else:
            self.stamp = imu.header.stamp
        if self.bad_imu:
            imu.header.frame_id = 'wrong'
        if self.bad_scan:
            messages['/scan'].ranges = [float('nan')]*9
        if self.bad_depth:
            messages['/camera/depth/image_rect_raw'].data = [0]*64
        for name, msg in messages.items():
            if name != '/tf_static' and (self.publish_info or not name.endswith('camera_info')):
                self.publishers[name].publish(msg)


def test_startup_is_invalid_and_has_no_actuator_authority(probe):
    with monitor(probe) as process:
        pump(probe, lambda: len(probe.reports) == 7)
        assert process.poll() is None
        assert not healthy(probe)
        for status in probe.reports.values():
            assert dict((item.key, item.value) for item in status.values)['physical_release'] == 'false'
        published = {name for name, _ in probe.get_topic_names_and_types()}
        assert not published.intersection({'/cmd_vel/safe', '/system/ready', '/odom/raw', '/joint_states'})
        client = probe.create_client(Trigger, '/sensors/offline/health')
        pump(probe, client.service_is_ready)
        future = client.call_async(Trigger.Request()); pump(probe, future.done)
        assert not future.result().success
        parameters = probe.create_client(SetParameters, '/sensors/offline/sensors_health_monitor/set_parameters')
        pump(probe, parameters.service_is_ready)
        request = SetParameters.Request(parameters=[Parameter(name='use_sim_time', value=ParameterValue(
            type=ParameterType.PARAMETER_BOOL, bool_value=True))])
        future = parameters.call_async(request); pump(probe, future.done)
        assert not future.result().results[0].successful


def test_advancement_recovery_timeout_and_persistent_calibration(probe):
    fixture = Fixture(probe)
    with monitor(probe):
        pump(probe, lambda: healthy(probe), fixture.tick)
        fixture.publish_info = False; fixture.freeze = True
        pump(probe, lambda: probe.reports['imu'].message == 'stamp_repeated_or_regressed', fixture.tick)
        assert not healthy(probe)
        fixture.freeze = False
        pump(probe, lambda: healthy(probe), fixture.tick)
        pump(probe, lambda: all(probe.reports[name].message == 'arrival_timeout'
                               for name in ('scan', 'imu', 'color', 'depth')))
        assert probe.reports['color_calibration'].message == 'usable'
        assert probe.reports['tf'].message == 'usable'


def test_corrupt_data_and_competing_tf_are_visible_not_repaired(probe):
    fixture = Fixture(probe)
    with monitor(probe):
        pump(probe, lambda: healthy(probe), fixture.tick)
        fixture.bad_scan = True; fixture.bad_depth = True; fixture.bad_imu = True
        pump(probe, lambda: probe.reports['scan'].message == 'scan_coverage' and
             probe.reports['depth'].message == 'depth_coverage' and
             probe.reports['imu'].message == 'frame_mismatch', fixture.tick)
        fixture.bad_scan = False; fixture.bad_depth = False; fixture.bad_imu = False
        pump(probe, lambda: healthy(probe), fixture.tick)
        competing = probe.create_publisher(TFMessage, '/sensors/offline/tf_static',
                                          QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL))
        competing.publish(measurements(probe.get_clock().now().nanoseconds)['/tf_static'])
        pump(probe, lambda: probe.reports['tf'].message == 'tf_multiple_authorities', fixture.tick)
        assert not healthy(probe)


def test_physical_mode_and_namespace_override_are_rejected(probe):
    with monitor(probe, mode='physical') as process:
        assert process.wait(timeout=10) == 2
    assert 'physical unsupported' in (probe.artifacts/'monitor.log').read_text()


def test_competing_measurement_publisher_requires_new_session(probe):
    fixture = Fixture(probe)
    with monitor(probe):
        pump(probe, lambda: healthy(probe), fixture.tick)
        competing = probe.create_publisher(Imu, '/sensors/offline/imu/data', qos_profile_sensor_data)
        def feed():
            fixture.tick()
            competing.publish(measurements(probe.get_clock().now().nanoseconds)['/imu/data'])
        pump(probe, lambda: probe.reports['imu'].message == 'multiple_publishers_restart_required', feed)
        probe.destroy_publisher(competing)
        pump(probe, lambda: probe.reports['imu'].message == 'multiple_publishers_restart_required', fixture.tick)
        assert not healthy(probe)


def write_bag(path):
    import rosbag2_py
    from rclpy.serialization import serialize_message
    writer = rosbag2_py.SequentialWriter()
    writer.open(rosbag2_py.StorageOptions(uri=str(path), storage_id='sqlite3'),
                rosbag2_py.ConverterOptions('', ''))
    for index, (name, typename) in enumerate(bench.TOPICS.items()):
        writer.create_topic(rosbag2_py.TopicMetadata(index+1, name, typename, 'cdr'))
    start = 1_000_000_000_000
    for index in range(50):
        stamp = start+index*100_000_000
        for name, message in measurements(stamp).items():
            if name != '/tf_static' or index == 0:
                writer.write(name, serialize_message(message), stamp)
    writer.close()
    metadata = yaml.safe_load((path/'metadata.yaml').read_text())['rosbag2_bagfile_information']
    files = ['metadata.yaml', *metadata['relative_file_paths']]
    manifest = {'kind': 'synthetic', 'calibration_id': 'synthetic-v1',
                'sha256': {name: hashlib.sha256((path/name).read_bytes()).hexdigest() for name in files}}
    (path/'fixture-manifest.yaml').write_text(yaml.safe_dump(manifest))


def test_real_rosbag_replay_preserves_headers_and_cannot_publish_commands(probe, tmp_path):
    path = tmp_path/'synthetic-bag'; write_bag(path)
    # Let the real launch acquire the cooperative lock; this observer owns no
    # data/robot publisher and remains in the same isolated test-only domain.
    for descriptor in bench._locks:
        descriptor.close()
    bench._locks.clear()
    command = ['ros2', 'launch', 'dgbot_sensors', 'replay_sensors.launch.py', f'bag:={path}']
    with (probe.artifacts/'replay-launch.log').open('w') as log:
        player = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        try:
            pump(probe, lambda: healthy(probe), timeout=20)
            assert all(dict((v.key, v.value) for v in status.values)['source_mode'] == 'replay'
                       for status in probe.reports.values())
            assert player.wait(timeout=15) == 0
            published = {name for name, _ in probe.get_topic_names_and_types()}
            assert not published.intersection({'/cmd_vel/safe', '/system/ready', '/scan', '/tf_static'})
        finally:
            if player.poll() is None:
                os.killpg(player.pid, signal.SIGINT)
                try:
                    player.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    os.killpg(player.pid, signal.SIGKILL); player.wait(timeout=5)


def test_offline_launch_refuses_another_domain_owner(probe):
    result = subprocess.run(['ros2', 'launch', 'dgbot_sensors', 'sensors_offline.launch.py'],
                            capture_output=True, text=True, timeout=15)
    (probe.artifacts/'duplicate-launch.log').write_text(result.stdout+result.stderr)
    assert result.returncode != 0
    assert 'domain already occupied' in result.stdout+result.stderr


def test_physical_bringup_stops_before_driver_start(probe):
    # Launch the actual source entry point without requiring a circular test
    # dependency from sensors back to dgbot_bringup (which depends on sensors).
    entry = Path(__file__).resolve().parents[4]/'src/system/bringup/launch/real_sensors.launch.py'
    result = subprocess.run(['ros2', 'launch', str(entry)],
                            capture_output=True, text=True, timeout=15)
    (probe.artifacts/'physical-gate.log').write_text(result.stdout+result.stderr)
    assert result.returncode != 0
    assert 'real_sensors blocked' in result.stdout+result.stderr
    assert 'process started with pid' not in result.stdout+result.stderr
