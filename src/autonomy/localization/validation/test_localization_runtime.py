"""Opt-in Sprint 7 gate: real Gazebo/official EKF, isolated from the user's robot.

Python here is test orchestration, not a production robot node. Motion checks
use the C++ motion_validator; only the relay injects faults into test topics.
"""

import copy
import json
import math
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[4]/'scripts'))
from timing_capture import start_capture, note_capture_state, summarize_capture

import yaml

from runtime_timing import SimulationDeadline, motion_simulation_budget

from ament_index_python.packages import get_package_share_directory
from diagnostic_msgs.msg import DiagnosticArray
from geometry_msgs.msg import TwistStamped
from nav_msgs.msg import Odometry
import numpy as np
import pytest
import rclpy
from rclpy.node import Node
from rclpy.parameter import Parameter
from rclpy.qos import DurabilityPolicy, QoSProfile, qos_profile_sensor_data
from rclpy.time import Time
from rcl_interfaces.srv import GetParameters
from robot_localization.srv import SetPose
from sensor_msgs.msg import Imu
from std_msgs.msg import Bool
from tf2_msgs.msg import TFMessage


def stamp_seconds(stamp):
    return stamp.sec + stamp.nanosec * 1e-9


def yaw(pose):
    q = pose.orientation
    return math.atan2(2 * (q.w * q.z + q.x * q.y), 1 - 2 * (q.y * q.y + q.z * q.z))


def angle(value):
    return math.atan2(math.sin(value), math.cos(value))


def diagnostic_level(status):
    # DiagnosticStatus.level is IDL byte, represented as bytes in Jazzy rclpy.
    return status.level[0] if isinstance(status.level, bytes) else int(status.level)


class Probe(Node):
    def __init__(self):
        super().__init__('sprint7_probe', parameter_overrides=[Parameter('use_sim_time', value=True)])
        self.latest = {}
        self.diagnostics = {}
        self.healthy = None
        self.forward = {'odom': False, 'imu': False}
        self.delay = {'odom': 0.0, 'imu': 0.0}
        self.bad_covariance = False
        self.bad_frame = False
        self.samples = []
        self.transforms = {}
        self.tf_counts = []
        self.tf_stamps = []
        self.outputs = {
            'odom': self.create_publisher(Odometry, '/test/localization/odom', 10),
            'imu': self.create_publisher(Imu, '/test/localization/imu', 10),
        }
        self.command = self.create_publisher(TwistStamped, '/cmd_vel/test', 10)
        self.create_subscription(Odometry, '/odom/raw', lambda msg: self.relay('odom', msg), 10)
        self.create_subscription(Imu, '/imu/data', lambda msg: self.relay('imu', msg), qos_profile_sensor_data)
        self.create_subscription(Odometry, '/ground_truth/odom', lambda msg: self.latest.update(truth=msg), 10)
        self.create_subscription(Odometry, '/odometry/filtered', self.filtered, 100)
        self.create_subscription(TFMessage, '/tf', self.tf, 100)
        self.create_subscription(DiagnosticArray, '/diagnostics', self.status, 10)
        self.create_subscription(
            Bool, '/localization/healthy', self.health,
            QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL),
        )

    def relay(self, name, msg):
        self.latest[name] = msg
        if not self.forward[name]:
            return
        outgoing = copy.deepcopy(msg)
        ns = max(0, int(stamp_seconds(msg.header.stamp) * 1e9) - int(self.delay[name] * 1e9))
        outgoing.header.stamp = Time(nanoseconds=ns).to_msg()
        if name == 'imu' and self.bad_covariance:
            outgoing.angular_velocity_covariance[8] = 0.0
        if name == 'imu' and self.bad_frame:
            outgoing.header.frame_id = 'invalid_imu_frame'
        self.outputs[name].publish(outgoing)

    def filtered(self, msg):
        self.latest['filtered'] = msg
        self.samples.append((msg, self.latest.get('truth')))

    def tf(self, msg):
        for transform in msg.transforms:
            if transform.header.frame_id == 'odom' and transform.child_frame_id == 'base_footprint':
                ns = transform.header.stamp.sec * 10**9 + transform.header.stamp.nanosec
                self.tf_stamps.append(ns)
                self.transforms[ns] = transform
            assert (transform.header.frame_id, transform.child_frame_id) != ('map', 'odom')

    def health(self, msg):
        self.healthy = msg.data

    def status(self, msg):
        for status in msg.status:
            if status.name.startswith('dgbot_localization/'):
                self.diagnostics[status.name.rsplit('/', 1)[1]] = status
                if status.name.endswith('/tf_authority'):
                    self.tf_counts.append(int(next(v.value for v in status.values if v.key == 'active_publishers')))

    def wait(self, predicate, timeout=10.0):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            rclpy.spin_once(self, timeout_sec=0.01)
            if predicate():
                return
        raise AssertionError('Timeout: ' + str({k: s.message for k, s in self.diagnostics.items()}))

    def pump(self, seconds):
        end = self.get_clock().now().nanoseconds + int(seconds * 1e9)
        self.wait(lambda: self.get_clock().now().nanoseconds >= end, max(10, seconds * 3))

    def wait_trajectory(self, process, sim_budget, report):
        deadline = SimulationDeadline(self.get_clock().now().nanoseconds * 1e-9,
                                      time.monotonic(), sim_budget)
        try:
            while True:
                rclpy.spin_once(self, timeout_sec=0.01)
                deadline.check(self.get_clock().now().nanoseconds * 1e-9, time.monotonic())
                if process.poll() is not None:
                    return
        finally:
            report['trajectory_timing'] = deadline.metrics()

    def healthy_again(self):
        self.forward = {'odom': True, 'imu': True}
        self.delay = {'odom': 0.0, 'imu': 0.0}
        self.bad_covariance = self.bad_frame = False
        self.pump(0.8)
        self.wait(lambda: self.healthy is True)

    def unhealthy(self, source):
        self.wait(lambda: self.healthy is False and diagnostic_level(self.diagnostics[source]) == 2)

    def drive(self, seconds, vx=0.0):
        end = self.get_clock().now().nanoseconds + int(seconds * 1e9)
        next_send = 0
        wall_deadline = time.monotonic() + 10
        while self.get_clock().now().nanoseconds < end:
            assert time.monotonic() < wall_deadline, 'Simulation clock stopped'
            current = self.get_clock().now().nanoseconds
            if current >= next_send:
                cmd = TwistStamped()
                cmd.header.stamp = self.get_clock().now().to_msg()
                cmd.header.frame_id = 'base_footprint'
                cmd.twist.linear.x = vx
                self.command.publish(cmd)
                next_send = current + 50_000_000
            rclpy.spin_once(self, timeout_sec=0.01)

    def parameter(self, node, name):
        client = self.create_client(GetParameters, f'/{node}/get_parameters')
        self.wait(client.service_is_ready)
        request = GetParameters.Request()
        request.names = [name]
        future = client.call_async(request)
        self.wait(future.done)
        result = future.result().values[0]
        self.destroy_client(client)
        return result


class Rig:
    def __init__(self, path):
        self.path = path
        payload = float(os.environ.get('DGBOT_VALIDATION_PAYLOAD_KG', '0.0'))
        assert math.isfinite(payload) and payload >= 0.0, 'Invalid simulated payload mass'
        self.report = {'payload_mass_kg': payload}
        self.processes = []
        self.handles = []
        self.env = os.environ.copy()
        self.env.update(
            ROS_DOMAIN_ID=str(30 + os.getpid() % 150),
            ROS_AUTOMATIC_DISCOVERY_RANGE='LOCALHOST',
            GZ_PARTITION=f'dgbot_sprint7_{os.getpid()}',
            ROS_LOG_DIR=str(path / 'ros'),
            GZ_SIM_LOG_PATH=str(path / 'gazebo'),
            XDG_CACHE_HOME=str(path / 'cache'),
        )
        self.env.pop('ROS_LOCALHOST_ONLY', None)
        os.environ.pop('ROS_LOCALHOST_ONLY', None)
        os.environ.update(self.env)
        rclpy.init()
        self.probe = Probe()
        try:
            # Refuse a colliding DDS domain before creating the robot backend.
            deadline = time.monotonic() + 1.5
            while time.monotonic() < deadline:
                rclpy.spin_once(self.probe, timeout_sec=0.01)
            assert self.probe.get_node_names() == ['sprint7_probe'], 'DDS domain already occupied'
            start_capture(self, wheel_odometry='/test/localization/odom', imu='/test/localization/imu')
            self.launch = self.start('simulation', [
                'ros2', 'launch', 'dgbot_localization', 'localization_sim.launch.py',
                'gui:=false', 'headless:=true', 'launch_rviz:=false', 'launch_ekf:=false',
                'allow_test_source:=true',
                f'payload_mass:={payload}',
                'odometry_topic:=/test/localization/odom', 'imu_topic:=/test/localization/imu',
            ])
            self.ekf = self.start_ekf()
        except BaseException:
            self.close()
            raise

    def start(self, label, command):
        handle = (self.path / f'{label}.log').open('w')
        self.handles.append(handle)
        proc = subprocess.Popen(
            command, env=self.env, stdout=handle, stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        self.processes.append(proc)
        return proc

    def start_ekf(self, label='ekf'):
        config = Path(get_package_share_directory('dgbot_localization')) / 'config' / 'ekf.yaml'
        return self.start(label, [
            'ros2', 'run', 'robot_localization', 'ekf_node', '--ros-args',
            '--params-file', str(config), '-p', 'use_sim_time:=true',
            '-p', 'odom0:=/test/localization/odom', '-p', 'imu0:=/test/localization/imu',
            '-r', 'cmd_vel:=/cmd_vel/safe',
        ])

    @staticmethod
    def stop(proc):
        # Only process groups created by this rig are signalled, never user nodes.
        for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGKILL):
            try:
                os.killpg(proc.pid, sig)
            except ProcessLookupError:
                break
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                continue
            if sig == signal.SIGINT:
                # Launch normally cleans children itself; terminate any remaining
                # members of this same owned group, even if the parent exited.
                try:
                    os.killpg(proc.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
            break

    def close(self):
        note_capture_state(self)
        for proc in reversed(self.processes):
            self.stop(proc)
        summarize_capture(self)
        self.probe.destroy_node()
        rclpy.try_shutdown()
        for handle in self.handles:
            handle.close()


@pytest.fixture(scope='module')
def rig(tmp_path_factory):
    path = Path(os.environ.get('DGBOT_VALIDATION_DIR', str(tmp_path_factory.mktemp('sprint7')))).resolve()
    path.mkdir(parents=True, exist_ok=True)
    instance = Rig(path)
    try:
        yield instance
    finally:
        # Stop owned simulation processes even if storing evidence fails.
        instance.close()
        instance.report['result'] = 'PASS' if (
            instance.report.get('trajectory_gate_pass', False) and
            instance.report.get('faults_and_restart_pass', False)
        ) else 'FAIL'
        (path / 'summary.json').write_text(json.dumps(instance.report, indent=2) + '\n')
        print(f'Artifacts: {path}')


def test_sprint7_trajectories(rig):
    probe = rig.probe
    report = rig.report
    probe.wait(lambda: all(name in probe.latest for name in ('odom', 'imu', 'truth')), 60)
    assert rig.launch.poll() is None and rig.ekf.poll() is None
    probe.pump(0.5)
    assert 'filtered' not in probe.latest and probe.healthy is False
    probe.forward['odom'] = True
    probe.wait(lambda: 'filtered' in probe.latest)
    probe.pump(0.5)
    assert probe.healthy is False
    assert probe.diagnostics['imu'].message == 'No messages received'
    report['startup_absent_imu'] = 'PASS: no false healthy state'
    # A second cold EKF startup proves IMU-only startup does not invent X/Y.
    probe.forward = {'odom': False, 'imu': False}
    rig.stop(rig.ekf)
    probe.pump(0.5)
    probe.latest.pop('filtered', None)
    rig.ekf = rig.start_ekf('ekf_absent_odom')
    probe.forward['imu'] = True
    probe.wait(lambda: 'filtered' in probe.latest)
    probe.pump(0.5)
    assert probe.healthy is False
    assert diagnostic_level(probe.diagnostics['wheel_odometry']) == 2
    p = probe.latest['filtered'].pose.pose.position
    assert math.hypot(p.x, p.y) < 0.01
    report['startup_absent_odom'] = 'PASS: no invented translation'
    probe.healthy_again()
    assert probe.parameter('mecanum_drive_controller', 'enable_odom_tf').bool_value is False
    assert probe.parameter('ekf_filter_node', 'publish_tf').bool_value is True
    assert probe.parameter('ekf_filter_node', 'use_control').bool_value is True
    assert probe.parameter('ekf_filter_node', 'stamped_control').bool_value is True
    assert probe.parameter('ekf_filter_node', 'control_timeout').double_value == (
        probe.parameter('mecanum_drive_controller', 'reference_timeout').double_value
    )
    subscribers = probe.get_subscriptions_info_by_topic('/cmd_vel/safe')
    assert len(subscribers) == 2
    assert {sub.node_name for sub in subscribers} == {'mecanum_drive_controller', 'ekf_filter_node'}

    # The existing C++ validator measures relative SE(2) deltas against Gazebo,
    # so world/odom origins and spawn yaw do not contaminate the comparison.
    config = Path(get_package_share_directory('dgbot_hardware')) / 'config' / 'motion_validation.yaml'
    probe.samples.clear()
    probe.transforms.clear()
    probe.tf_counts.clear()
    probe.tf_stamps.clear()
    validator = rig.start('motion', [
        'ros2', 'run', 'dgbot_hardware', 'motion_validator', '--ros-args',
        '--params-file', str(config), '-p', 'use_sim_time:=true', '-p', 'run_validation:=true',
        '-p', 'backend:=sim', '-p', 'odometry_topic:=/odometry/filtered',
        '-p', 'ground_truth_topic:=/ground_truth/odom', '-p', 'command_topic:=/cmd_vel/test',
        '-p', 'include_diagonals:=true', '-p', 'settle_duration:=1.5',
    ])
    profile = yaml.safe_load(config.read_text())['motion_validator']['ros__parameters']
    # The validator's phase durations use simulation time, not host wall time.
    # Keep its physical/dynamics limits unchanged while bounding both clocks.
    budget = motion_simulation_budget(8, profile['repeat_count'], 1.5,
                                      profile['motion_duration'], profile['max_stop_time'],
                                      profile['control_rate_hz'])
    probe.wait_trajectory(validator, budget, report)
    motion_log = (rig.path / 'motion.log').read_text()
    report['motion_dynamics_pass'] = validator.returncode == 0
    report['motion_failed_criteria'] = re.findall(r'\[motion_validator\]:   - (.+)', motion_log)
    cases = re.findall(
        r'(?:PASS|FAIL) (\w+): expected=([-\d.]+) actual=([-\d.]+) cross_m=([\d.]+) '
        r'cross_rad=([\d.]+) odom_m=([\d.]+) odom_rad=([\d.]+) stop=([\d.]+)', motion_log,
    )
    assert len(cases) == 16
    report['motion_cases'] = len(cases)
    report['max_position_error_m'] = max(float(case[5]) for case in cases)
    report['max_yaw_error_rad'] = max(float(case[6]) for case in cases)
    report['max_zero_command_stop_s'] = max(float(case[7]) for case in cases)

    stamps = [stamp_seconds(msg.header.stamp) for msg, _ in probe.samples]
    assert len(stamps) > 100
    assert all(b >= a for a, b in zip(stamps, stamps[1:]))
    rate = (len(stamps) - 1) / (stamps[-1] - stamps[0])
    assert 27 <= rate <= 33
    report['simulated_output_hz'] = rate
    assert probe.tf_counts and all(count == 1 for count in probe.tf_counts)
    assert all(b >= a for a, b in zip(probe.tf_stamps, probe.tf_stamps[1:]))
    assert len(probe.get_publishers_info_by_topic('/odometry/filtered')) == 1
    report['tf_authorities'] = 1

    velocity_errors = []
    tf_matches = 0
    for msg, truth in probe.samples:
        assert msg.header.frame_id == 'odom' and msg.child_frame_id == 'base_footprint'
        for covariance in (msg.pose.covariance, msg.twist.covariance):
            matrix = np.asarray(covariance).reshape(6, 6)
            assert np.isfinite(matrix).all()
            assert np.allclose(matrix, matrix.T, atol=1e-8)
            assert np.linalg.eigvalsh(matrix).min() >= -1e-8
        q = msg.pose.pose.orientation
        assert abs(q.x*q.x + q.y*q.y + q.z*q.z + q.w*q.w - 1) < 0.001
        ns = msg.header.stamp.sec * 10**9 + msg.header.stamp.nanosec
        if ns in probe.transforms:
            t = probe.transforms[ns]
            assert abs(t.transform.translation.x - msg.pose.pose.position.x) < 1e-6
            assert abs(t.transform.translation.y - msg.pose.pose.position.y) < 1e-6
            tf_matches += 1
        if truth is not None and abs(stamp_seconds(truth.header.stamp) - stamp_seconds(msg.header.stamp)) < 0.05:
            a, b = msg.twist.twist, truth.twist.twist
            velocity_errors.append((a.linear.x - b.linear.x, a.linear.y - b.linear.y, a.angular.z - b.angular.z))
    assert tf_matches > 100
    assert len(velocity_errors) > 100
    rms = np.sqrt(np.mean(np.asarray(velocity_errors)**2, axis=0))
    assert rms[0] <= 0.03 and rms[1] <= 0.03 and rms[2] <= 0.04
    report['velocity_rmse_vx_vy_wz'] = rms.tolist()
    report['covariance_finite_symmetric_psd'] = True
    (rig.path / 'summary.json').write_text(json.dumps(report, indent=2) + '\n')
    print('Covariance, output frequency and sole TF authority: PASS', flush=True)
    assert validator.returncode == 0, motion_log[-8000:]
    report['trajectory_gate_pass'] = True


def test_sprint7_faults_and_restart(rig):
    # Do not let a failed dynamics gate conceal independent fault coverage.
    probe = rig.probe
    report = rig.report
    probe.wait(lambda: all(name in probe.latest for name in ('odom', 'imu', 'truth')), 60)
    probe.healthy_again()
    probe.drive(0.5)
    probe.pump(1.5)

    # Deliberately duplicate the same target transform on a second publisher.
    # Counting all /tf publishers would incorrectly count wheel TF from RSP.
    extra_tf = probe.create_publisher(TFMessage, '/tf', 10)
    probe.wait(lambda: extra_tf.get_subscription_count() > 0)
    transform = copy.deepcopy(list(probe.transforms.values())[-1])
    for _ in range(5):
        transform.header.stamp = probe.get_clock().now().to_msg()
        extra_tf.publish(TFMessage(transforms=[transform]))
        probe.pump(0.1)
    probe.unhealthy('tf_authority')
    assert probe.diagnostics['tf_authority'].message.startswith('Multiple')
    report['duplicate_tf_detection'] = 'PASS: target-transform publisher GIDs monitored'
    probe.destroy_publisher(extra_tf)
    probe.healthy_again()

    # Every fault is tested at rest; fresh EKF output must not hide stale inputs.
    for source, status, index in (('imu', 'imu', 35), ('odom', 'wheel_odometry', 0)):
        before = probe.latest['filtered'].twist.covariance[index]
        count = len(probe.samples)
        probe.forward[source] = False
        probe.unhealthy(status)
        probe.pump(1.0)
        after = probe.latest['filtered'].twist.covariance[index]
        assert after > before + 1e-5, (source, before, after)
        assert len(probe.samples) > count + 15
        report[f'loss_{source}'] = {'prediction_continues': True, 'variance_before': before, 'variance_after': after}
        probe.healthy_again()

    for source, status in (('imu', 'imu'), ('odom', 'wheel_odometry')):
        probe.delay[source] = 0.6
        probe.unhealthy(status)
        probe.pump(0.7)
        assert rig.ekf.poll() is None
        report[f'delay_{source}_600ms'] = 'PASS: diagnosed as stale'
        probe.healthy_again()

    for attribute in ('bad_covariance', 'bad_frame'):
        setattr(probe, attribute, True)
        probe.unhealthy('imu')
        assert probe.diagnostics['imu'].message == 'Invalid frame, value or covariance'
        report[attribute] = 'PASS: invalid input diagnosed'
        probe.healthy_again()

    # Stop command production during complete sensor loss. The controller's
    # independent reference watchdog stops the physical model, not the EKF.
    probe.drive(0.6, vx=0.1)
    assert abs(probe.latest['truth'].twist.twist.linear.x) > 0.04
    probe.forward = {'odom': False, 'imu': False}
    stopped_at = probe.get_clock().now().nanoseconds
    probe.unhealthy('wheel_odometry')
    probe.wait(lambda: abs(probe.latest['truth'].twist.twist.linear.x) < 0.02)
    stop_time = (probe.get_clock().now().nanoseconds - stopped_at) * 1e-9
    assert probe.healthy is False
    report['complete_loss_physical_timeout_stop_s'] = stop_time
    report['complete_loss_physical_timeout_stop_pass'] = stop_time <= 0.65
    probe.pump(0.5)
    probe.healthy_again()

    # Restart just the EKF at rest, with inputs gated until set_pose restores
    # the continuous odom origin. An unattended zero-origin reset is not safe
    # for navigation and is deliberately NOT configured as automatic respawn.
    poses = [msg.pose.pose for msg, _ in probe.samples]
    position_steps = [math.hypot(b.position.x - a.position.x, b.position.y - a.position.y)
                      for a, b in zip(poses, poses[1:])]
    yaw_steps = [abs(angle(yaw(b) - yaw(a))) for a, b in zip(poses, poses[1:])]
    for msg, _ in probe.samples:
        assert np.isfinite(msg.pose.covariance).all() and np.isfinite(msg.twist.covariance).all()
    report['max_position_step_including_faults_m'] = max(position_steps)
    report['max_yaw_step_including_faults_rad'] = max(yaw_steps)
    report['fault_recovery_continuity_pass'] = max(position_steps) <= 0.05 and max(yaw_steps) <= 0.05
    probe.drive(0.5)
    probe.pump(0.5)
    saved = copy.deepcopy(probe.latest['filtered'])
    probe.forward = {'odom': False, 'imu': False}
    rig.stop(rig.ekf)
    probe.unhealthy('ekf_output')
    probe.pump(0.3)
    probe.tf_counts.clear()
    probe.tf_stamps.clear()
    probe.samples.clear()
    rig.ekf = rig.start_ekf('ekf_restart')
    client = probe.create_client(SetPose, '/set_pose')
    probe.wait(client.service_is_ready)
    request = SetPose.Request()
    request.pose.header.frame_id = 'odom'
    request.pose.header.stamp = probe.get_clock().now().to_msg()
    request.pose.pose = saved.pose
    future = client.call_async(request)
    probe.wait(future.done)
    assert future.exception() is None
    probe.healthy_again()
    probe.destroy_client(client)
    first = probe.samples[0][0]
    restart_error = math.hypot(
        first.pose.pose.position.x - saved.pose.pose.position.x,
        first.pose.pose.position.y - saved.pose.pose.position.y,
    )
    restart_yaw = abs(angle(yaw(first.pose.pose) - yaw(saved.pose.pose)))
    assert restart_error <= 0.02 and restart_yaw <= 0.02
    assert probe.tf_counts[-1] == 1
    assert len(probe.get_publishers_info_by_topic('/odometry/filtered')) == 1
    report['restored_ekf_restart'] = {'position_jump_m': restart_error, 'yaw_jump_rad': restart_yaw}
    report['restored_restart_pass'] = True
    report['faults_and_restart_pass'] = (
        report['complete_loss_physical_timeout_stop_pass'] and
        report['fault_recovery_continuity_pass']
    )
    report['result'] = 'PASS' if (
        report.get('trajectory_gate_pass', False) and report['faults_and_restart_pass']
    ) else 'FAIL'
    (rig.path / 'summary.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2), flush=True)
    assert report['complete_loss_physical_timeout_stop_pass'], (
        f'Physical timeout stop {stop_time:.3f}s exceeds the predeclared 0.650s limit'
    )
    assert report['fault_recovery_continuity_pass'], 'Pose correction after fault exceeds the 0.050 limit'
