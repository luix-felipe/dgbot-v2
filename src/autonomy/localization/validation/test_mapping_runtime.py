"""Opt-in Sprint 8 gate: isolated closed routes, export and clean map reload.

Finite Python test orchestration only. Never run against physical hardware.
"""

import importlib.util
import json
import math
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[4]/'scripts'))
from timing_capture import start_capture, note_capture_state, summarize_capture

from ament_index_python.packages import get_package_share_directory
from diagnostic_msgs.msg import DiagnosticArray
from geometry_msgs.msg import TransformStamped, TwistStamped
from nav_msgs.msg import OccupancyGrid, Odometry
import numpy as np
import pytest
import yaml
import rclpy
from rclpy.node import Node
from rclpy.parameter import Parameter
from rclpy.qos import DurabilityPolicy, QoSProfile, qos_profile_sensor_data
from rclpy.time import Time
from sensor_msgs.msg import LaserScan
from std_msgs.msg import Bool
from tf2_msgs.msg import TFMessage
from tf2_ros import Buffer, TransformException, TransformListener


def seconds(stamp):
    return stamp.sec + stamp.nanosec * 1e-9


def yaw(q):
    return math.atan2(2 * (q.w * q.z + q.x * q.y), 1 - 2 * (q.y * q.y + q.z * q.z))


def wrap(a):
    return math.atan2(math.sin(a), math.cos(a))


def optimizer_costs(log):
    costs = re.findall(r'Initial\s+([\d.eE+-]+).*?Final\s+([\d.eE+-]+)', log, re.DOTALL)
    return [dict(initial_cost=float(a), final_cost=float(b)) for a, b in costs]


def map_surface_metrics(grid, world, initial_tf, initial_truth):
    """Distance from occupied cell centers to this world's static box surfaces.

    Ground truth is an offline observer, never an input to SLAM or the EKF.
    This is not a coverage/completeness or physical calibration metric.
    """
    occupied = np.flatnonzero(np.asarray(grid.data) >= 65)
    assert len(occupied), 'No occupied cells to evaluate'
    x = (occupied % grid.info.width + 0.5) * grid.info.resolution
    y = (occupied // grid.info.width + 0.5) * grid.info.resolution
    angle = yaw(grid.info.origin.orientation)
    mx = math.cos(angle) * x - math.sin(angle) * y + grid.info.origin.position.x
    my = math.sin(angle) * x + math.cos(angle) * y + grid.info.origin.position.y
    mx -= initial_tf.transform.translation.x
    my -= initial_tf.transform.translation.y
    angle = yaw(initial_tf.transform.rotation) - yaw(initial_truth.pose.pose.orientation)
    wx = math.cos(angle) * mx + math.sin(angle) * my + initial_truth.pose.pose.position.x
    wy = -math.sin(angle) * mx + math.cos(angle) * my + initial_truth.pose.pose.position.y
    distances = []
    for model in ET.parse(world).getroot().find('world').findall('model'):
        box = model.find('link/collision/geometry/box/size')
        if model.findtext('static') != 'true' or box is None:
            continue
        pose = [float(value) for value in model.findtext('pose', '0 0 0 0 0 0').split()]
        assert pose[3:5] == [0.0, 0.0], 'Only planar boxes supported by this metric'
        assert model.find('link/pose') is None, 'Link offsets need explicit composition'
        size = [float(value) for value in box.text.split()]
        dx, dy = wx - pose[0], wy - pose[1]
        lx = np.abs(math.cos(pose[5]) * dx + math.sin(pose[5]) * dy) - size[0] / 2
        ly = np.abs(-math.sin(pose[5]) * dx + math.cos(pose[5]) * dy) - size[1] / 2
        # Outside: distance to box. Inside: distance to closest boundary.
        outside = np.hypot(np.maximum(lx, 0), np.maximum(ly, 0))
        inside = np.minimum(-lx, -ly)
        distances.append(np.where((lx <= 0) & (ly <= 0), inside, outside))
    assert distances, 'No static box surfaces in the labelled world'
    nearest = np.min(distances, axis=0)
    return dict(occupied_cells=int(len(occupied)),
                surface_error_p95_m=float(np.percentile(nearest, 95)),
                surface_outlier_fraction=float(np.mean(nearest > 0.15)))


class Probe(Node):
    def __init__(self):
        super().__init__('sprint8_probe', parameter_overrides=[Parameter('use_sim_time', value=True)])
        self.grid = self.truth = self.scan = self.filtered = None
        self.slam_scan = None
        self.healthy = False
        self.diagnostic_faults = []
        self.diagnostic_state = {}
        self.scan_stamps = []
        self.buffer = Buffer(node=self)
        self.listener = TransformListener(self.buffer, self)
        self.command = self.create_publisher(TwistStamped, '/cmd_vel/test', 10)
        self.create_subscription(LaserScan, '/scan', self.on_scan, qos_profile_sensor_data)
        self.create_subscription(LaserScan, '/scan/slam', self.on_slam_scan, qos_profile_sensor_data)
        latched = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)
        self.create_subscription(OccupancyGrid, '/map', self.on_map, latched)
        self.create_subscription(Bool, '/localization/healthy', self.on_health, latched)
        self.create_subscription(DiagnosticArray, '/diagnostics', self.on_diagnostics, 10)
        self.create_subscription(Odometry, '/ground_truth/odom', self.on_truth, 10)
        self.create_subscription(Odometry, '/odometry/filtered', self.on_filtered, 10)

    def on_scan(self, msg):
        assert msg.header.frame_id == 'laser_frame'
        assert msg.range_min == pytest.approx(0.05) and msg.range_max == pytest.approx(25.0)
        assert len(msg.ranges) == 819 and msg.angle_increment > 0
        assert not any(math.isnan(value) for value in msg.ranges)
        stamp = seconds(msg.header.stamp)
        assert not self.scan_stamps or stamp >= self.scan_stamps[-1]
        self.scan_stamps.append(stamp)
        self.scan = msg

    def on_slam_scan(self, msg):
        assert msg.header.frame_id == 'laser_frame' and len(msg.ranges) == 819
        assert msg.range_min == pytest.approx(0.05) and msg.range_max == pytest.approx(25.0)
        for i, distance in enumerate(msg.ranges):
            if not math.isfinite(distance):
                continue
            angle = msg.angle_min + i * msg.angle_increment
            # This profile's static laser offset: x=0.270 m, yaw=0.
            x, y = 0.270 + distance * math.cos(angle), distance * math.sin(angle)
            assert not (-0.35 < x < 0.35 and -0.35 < y < 0.35), 'Unmasked self return'
        self.slam_scan = msg

    def on_map(self, msg):
        assert msg.header.frame_id == 'map' and msg.info.resolution == pytest.approx(0.05)
        assert msg.info.width > 0 and msg.info.height > 0
        assert len(msg.data) == msg.info.width * msg.info.height
        assert all(-1 <= value <= 100 for value in msg.data)
        self.grid = msg

    def on_truth(self, msg):
        self.truth = msg

    def on_filtered(self, msg):
        self.filtered = msg

    def on_health(self, msg):
        self.healthy = msg.data

    def on_diagnostics(self, message):
        for status in message.status:
            if not status.name.startswith('dgbot_localization/'):
                continue
            level = status.level[0] if isinstance(status.level, bytes) else int(status.level)
            state = (level, status.message)
            if self.diagnostic_state.get(status.name) != state and level != 0:
                self.diagnostic_faults.append(dict(
                    component=status.name, level=level, reason=status.message,
                    sim_s=self.get_clock().now().nanoseconds * 1e-9,
                    values={item.key: item.value for item in status.values}))
                self.diagnostic_faults = self.diagnostic_faults[-256:]
            self.diagnostic_state[status.name] = state

    def wait(self, predicate, timeout=30):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            rclpy.spin_once(self, timeout_sec=0.01)
            if predicate():
                return
        raise AssertionError(
            f'Timeout: map={self.grid is not None}, truth={self.truth is not None}, '
            f'healthy={self.healthy}, TF={self.transform() is not None}, '
            f'clock={self.get_clock().now().nanoseconds * 1e-9:.3f}s')

    def transform(self):
        try:
            return self.buffer.lookup_transform('map', 'base_footprint', Time())
        except TransformException:
            return None

    def ready(self):
        return (self.grid is not None and self.slam_scan is not None
                and self.truth is not None and self.filtered is not None
                and self.healthy and self.transform() is not None)

    def send(self, vx=0.0, vy=0.0):
        msg = TwistStamped()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.header.frame_id = 'base_footprint'
        # ROSIDL C conversion requires Python floats, even when assertions are disabled.
        msg.twist.linear.x, msg.twist.linear.y = float(vx), float(vy)
        self.command.publish(msg)

    def drive(self, duration, vx=0.0, vy=0.0):
        end = self.get_clock().now().nanoseconds + int(duration * 1e9)
        deadline, next_send = time.monotonic() + duration * 6 + 20, 0
        try:
            while self.get_clock().now().nanoseconds < end:
                assert time.monotonic() < deadline, 'Simulation clock stalled'
                rclpy.spin_once(self, timeout_sec=0.01)
                now = self.get_clock().now().nanoseconds
                assert self.healthy, f'Localization unhealthy: abort simulated route; {self.diagnostic_faults[-4:]}'
                assert self.scan is not None and now * 1e-9 - seconds(self.scan.header.stamp) < 0.5
                assert self.slam_scan is not None and now * 1e-9 - seconds(self.slam_scan.header.stamp) < 0.5
                transform = self.transform()
                assert transform is not None and abs(now * 1e-9 - seconds(transform.header.stamp)) < 0.5
                if now >= next_send:
                    self.send(vx, vy)
                    next_send = now + 50_000_000
        finally:
            if rclpy.ok():
                self.send()


class Rig:
    def __init__(self, path):
        self.path, self.processes, self.handles = path, [], []
        self.motion_started = False
        self.report = {'result': 'FAIL', 'loops': []}
        self.env = os.environ.copy()
        self.env.pop('ROS_LOCALHOST_ONLY', None)
        self.env.update(ROS_DOMAIN_ID=str(30 + os.getpid() % 150),
                        ROS_AUTOMATIC_DISCOVERY_RANGE='LOCALHOST',
                        GZ_PARTITION=f'dgbot_sprint8_{os.getpid()}_{path.name}',
                        ROS_LOG_DIR=str(path / 'ros'), XDG_CACHE_HOME=str(path / 'cache'))
        # A fresh rclpy context must use the same domain as subprocesses.
        os.environ.pop('ROS_LOCALHOST_ONLY', None)
        os.environ.update(self.env)
        rclpy.init()
        self.probe = Probe()

    def start(self, label, command):
        handle = (self.path / f'{label}.log').open('w')
        self.handles.append(handle)
        proc = subprocess.Popen(command, env=self.env, stdout=handle,
                                stderr=subprocess.STDOUT, start_new_session=True)
        self.processes.append(proc)
        (self.path / f'{label}.pid').write_text(str(proc.pid) + '\n')
        if label == 'mapping':
            self.motion_started = True
        return proc

    @staticmethod
    def stop(proc):
        for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGKILL):
            try:
                os.killpg(proc.pid, sig)
            except ProcessLookupError:
                return
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                continue
            try:
                os.killpg(proc.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            return

    def close(self):
        note_capture_state(self)
        try:
            if self.motion_started and rclpy.ok():
                self.probe.send()
            # Motion has already been inhibited by drive()'s finally block.
            # Collect the companion diagnostic queued after a false Bool;
            # this cannot resume the route or turn a failed assertion green.
            deadline = time.monotonic() + 0.25
            while rclpy.ok() and time.monotonic() < deadline:
                rclpy.spin_once(self.probe, timeout_sec=0.01)
        finally:
            # Ctrl-C may invalidate rclpy before teardown; always reap our groups.
            for proc in reversed(self.processes):
                self.stop(proc)
            summarize_capture(self)
            self.probe.destroy_node()
            rclpy.try_shutdown()
            for handle in self.handles:
                handle.close()
            self.report['localization_faults'] = self.probe.diagnostic_faults
            (self.path / 'summary.json').write_text(json.dumps(self.report, indent=2) + '\n')


@pytest.fixture
def rig(tmp_path, request):
    base = Path(os.environ.get('DGBOT_VALIDATION_DIR', str(tmp_path))).resolve()
    path = base / request.node.name
    path.mkdir(parents=True, exist_ok=False)
    try:
        for package in ('slam_toolbox', 'laser_filters', 'nav2_map_server', 'robot_localization', 'ros_gz_sim',
                        'gz_ros2_control', 'mecanum_drive_controller', 'xacro',
                        'dgbot_localization', 'dgbot_sensors', 'dgbot_hardware', 'dgbot_safety'):
            get_package_share_directory(package)
    except LookupError as error:
        (path / 'summary.json').write_text(json.dumps(dict(
            result='BLOCKED', phase='preflight', reason=str(error), backend_started=False,
        ), indent=2) + '\n')
        raise
    instance = Rig(path)
    try:
        # Refuse occupied domains; never join another robot's command graph.
        end = time.monotonic() + 1.5
        while time.monotonic() < end:
            rclpy.spin_once(instance.probe, timeout_sec=0.01)
        assert instance.probe.get_node_names() == ['sprint8_probe'], 'DDS domain occupied'
        start_capture(instance)
        yield instance
    finally:
        instance.close()


@pytest.mark.parametrize('repetition', [1, 2])
def test_mapping_closed_route_export_reload(rig, repetition):
    probe = rig.probe
    authority = rig.start('tf_authority', [
        'ros2', 'run', 'dgbot_localization', 'tf_authority_probe',
    ])
    simulation = rig.start('mapping', [
        'ros2', 'launch', 'dgbot_localization', 'mapping_sim.launch.py',
        'headless:=true', 'gui:=false', 'launch_rviz:=false',
        'allow_test_source:=true',
        'y:=2.0',
    ])
    probe.wait(probe.ready, 90)
    probe.drive(3)
    initial_tf, initial_truth = probe.transform(), probe.truth
    rig.report['raw_scan_self_returns'] = sum(
        math.isfinite(value) and value < 0.70 for value in probe.scan.ranges)
    rig.report['masked_scan_returns'] = sum(math.isnan(value) for value in probe.slam_scan.ranges)
    assert rig.report['masked_scan_returns'] > 0
    rig.report['alignment'] = dict(
        map_x=initial_tf.transform.translation.x, map_y=initial_tf.transform.translation.y,
        map_yaw=yaw(initial_tf.transform.rotation), truth_x=initial_truth.pose.pose.position.x,
        truth_y=initial_truth.pose.pose.position.y, truth_yaw=yaw(initial_truth.pose.pose.orientation))
    world = Path(get_package_share_directory('dgbot_description')) / 'worlds/factory_floor.sdf'
    rig.report['initial_map_surfaces'] = map_surface_metrics(
        probe.grid, world, initial_tf, initial_truth)
    initial_position = initial_tf.transform.translation
    initial_yaw = yaw(initial_tf.transform.rotation)
    truth_yaw = yaw(initial_truth.pose.pose.orientation)
    for loop in range(2):
        # Leave the 3 m linked-neighborhood before revisiting: x=4..6, y=-2..2.
        for leg, (duration, vx, vy) in enumerate((
                (2 / 0.15, -0.15, 0), (4 / 0.15, 0, 0.15),
                (2 / 0.15, 0.15, 0), (4 / 0.15, 0, -0.15)), 1):
            probe.drive(duration, vx, vy)
            probe.drive(1)
            current = probe.transform().transform.translation
            truth = probe.truth.pose.pose.position
            filtered = probe.filtered.pose.pose.position
            rig.report.setdefault('legs', []).append(dict(
                loop=loop + 1, leg=leg, map_x=current.x, map_y=current.y,
                truth_x=truth.x, truth_y=truth.y, odom_x=filtered.x, odom_y=filtered.y))
            print(f'Run {repetition}, loop {loop + 1}, leg {leg}: '
                  f'map=({current.x:.3f},{current.y:.3f}), '
                  f'truth=({truth.x:.3f},{truth.y:.3f}), '
                  f'odom=({filtered.x:.3f},{filtered.y:.3f})', flush=True)
        probe.drive(3)
        current = probe.transform()
        gt = probe.truth.pose.pose
        dx = gt.position.x - initial_truth.pose.pose.position.x
        dy = gt.position.y - initial_truth.pose.pose.position.y
        # Ground truth is never fused. Align its initial orientation to map coordinates.
        rotation = initial_yaw - truth_yaw
        expected_dx = math.cos(rotation) * dx - math.sin(rotation) * dy
        expected_dy = math.sin(rotation) * dx + math.cos(rotation) * dy
        estimated_dx = current.transform.translation.x - initial_position.x
        estimated_dy = current.transform.translation.y - initial_position.y
        metric = dict(loop=loop + 1, physical_return_m=math.hypot(dx, dy),
                      slam_return_m=math.hypot(estimated_dx, estimated_dy),
                      relative_position_error_m=math.hypot(estimated_dx - expected_dx, estimated_dy - expected_dy),
                      relative_yaw_error_rad=abs(wrap(
                          yaw(current.transform.rotation) - initial_yaw - yaw(gt.orientation) + truth_yaw)))
        rig.report['loops'].append(metric)
        print(f'Run {repetition}: {json.dumps(metric)}', flush=True)
        assert metric['physical_return_m'] <= 0.15
        assert metric['slam_return_m'] <= 0.20
        assert metric['relative_position_error_m'] <= 0.15
        assert metric['relative_yaw_error_rad'] <= 0.10
    assert simulation.poll() is None
    assert authority.poll() is None, 'TF authority observer failed'
    rig.stop(authority)
    assert 'TF_AUTHORITY_PASS map->odom=1 odom->base_footprint=1' in (
        rig.path / 'tf_authority.log').read_text()
    rig.report['tf_authorities_unique'] = True
    stamps = np.unique(probe.scan_stamps)
    scan_rate = (len(stamps) - 1) / (stamps[-1] - stamps[0])
    rig.report['scan_hz'] = float(scan_rate)
    assert 12 <= scan_rate <= 18 and np.max(np.diff(stamps)) <= 0.5
    known = sum(v >= 0 for v in probe.grid.data)
    rig.report['known_area_m2'] = known * probe.grid.info.resolution**2
    assert rig.report['known_area_m2'] >= 20
    surfaces = map_surface_metrics(probe.grid, world, initial_tf, initial_truth)
    rig.report['final_map_surfaces'] = surfaces
    assert surfaces['surface_error_p95_m'] <= 0.15
    assert surfaces['surface_outlier_fraction'] <= 0.05

    # With mapping mode and no manual graph operations, Karto calls CorrectPoses
    # (and thus Ceres) on automatic loop closure. Do not infer this from low drift.
    log = (rig.path / 'mapping.log').read_text()
    costs = optimizer_costs(log)
    rig.report['optimizer_events'] = costs
    assert costs, 'No automatic loop optimization observed; extend the free route'
    assert all(math.isfinite(event['initial_cost']) and math.isfinite(event['final_cost'])
               and event['final_cost'] <= event['initial_cost'] for event in costs), (
                   'Loop optimizer did not reduce its objective')

    share = Path(get_package_share_directory('dgbot_localization'))
    workspace = Path(__file__).resolve().parents[4]
    output = rig.path / 'bundle'
    export = rig.start('export', [
        'ros2', 'run', 'dgbot_localization', 'save_mapping_bundle',
        '--output', str(output), '--version', f'gate-{repetition}',
        '--environment', 'factory_floor-sim', '--world', str(world),
        '--slam-config', str(share / 'config/slam_mapping.yaml'), '--workspace', str(workspace),
    ])
    probe.wait(lambda: export.poll() is not None, 120)
    assert export.returncode == 0
    rig.stop(simulation)
    probe.wait(lambda: not {'slam_toolbox', 'ekf_filter_node', 'controller_manager'}.intersection(
        probe.get_node_names()), 30)
    # Reload in a graph without SLAM/EKF/Gazebo. Map server does not localize or publish TF.
    probe.grid = None
    server = rig.start('reload', [
        'ros2', 'launch', 'dgbot_localization', 'saved_map.launch.py',
        f'map:={output / "map.yaml"}',
    ])
    probe.wait(lambda: probe.grid is not None, 30)
    assert server.poll() is None
    probe.wait(lambda: len(probe.get_publishers_info_by_topic('/map')) == 1 and
               probe.get_publishers_info_by_topic('/map')[0].node_name == 'map_server', 30)
    # Read the PGM header/raster with the same validator tested offline.
    spec = importlib.util.spec_from_file_location(
        'bundle', Path(__file__).parents[1] / 'scripts/save_mapping_bundle.py')
    bundle = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bundle)
    saved = bundle.validate_map(output / 'map.yaml')
    raw = (output / 'map.pgm').read_bytes()
    pixels = np.frombuffer(raw[-saved['width'] * saved['height']:], dtype=np.uint8)
    metadata = yaml.safe_load((output / 'map.yaml').read_text())
    occupancy = 1 - pixels / 255 if metadata['negate'] == 0 else pixels / 255
    expected = np.where(occupancy >= metadata['occupied_thresh'], 100,
                        np.where(occupancy <= metadata['free_thresh'], 0, -1)).reshape(
                            saved['height'], saved['width'])
    expected = np.flipud(expected).ravel()
    assert (probe.grid.info.width, probe.grid.info.height) == (saved['width'], saved['height'])
    assert np.array_equal(np.asarray(probe.grid.data), expected)
    assert probe.grid.info.origin.position.x == pytest.approx(saved['origin'][0])
    assert probe.grid.info.origin.position.y == pytest.approx(saved['origin'][1])
    assert yaw(probe.grid.info.origin.orientation) == pytest.approx(saved['origin'][2])
    manifest = json.loads((output / 'manifest.json').read_text())
    assert manifest['approval'] == 'UNAPPROVED'
    assert all(bundle.digest(output / name) == digest for name, digest in manifest['files'].items())
    rig.report.update(result='PASS', reload_cells_equal=True, bundle=str(output),
                      loop_note='Automatic Ceres optimization observed in mapping-only run; '
                      'costs and closed-route residuals recorded separately.')


def test_tf_probe_rejects_duplicate_authorities(rig):
    observer = rig.start('tf_duplicate', [
        'ros2', 'run', 'dgbot_localization', 'tf_authority_probe',
    ])
    publishers = [rig.probe.create_publisher(TFMessage, '/tf', 10) for _ in range(2)]
    rig.probe.wait(lambda: all(pub.get_subscription_count() >= 2 for pub in publishers))
    transform = TransformStamped()
    transform.header.frame_id, transform.child_frame_id = 'map', 'odom'
    transform.transform.rotation.w = 1.0

    # Graph discovery can report the matched subscriptions shortly before the
    # DDS writer/reader association is ready to deliver data. Keep both fake
    # authorities active during the finite wait instead of relying on a single
    # publication at that boundary. The observer must still identify two
    # distinct publisher GIDs and terminate with failure.
    def publish_until_rejected():
        for publisher in publishers:
            publisher.publish(TFMessage(transforms=[transform]))
        return observer.poll() is not None

    rig.probe.wait(publish_until_rejected)
    assert observer.returncode != 0
    assert 'TF_AUTHORITY_FAIL map->odom=2' in (rig.path / 'tf_duplicate.log').read_text()
    rig.report.update(result='PASS', duplicate_tf_rejected=True)
