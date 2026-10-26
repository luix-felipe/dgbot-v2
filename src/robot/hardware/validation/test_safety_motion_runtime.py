"""Mock-backend Sprint 10 gate: logical faults must stop wheel commands."""

import json
import os
from pathlib import Path
import signal
import subprocess
import time

from ament_index_python.packages import get_package_share_directory
from diagnostic_msgs.msg import DiagnosticArray
from geometry_msgs.msg import TwistStamped
from nav_msgs.msg import Odometry
import pytest
import rclpy
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
from sensor_msgs.msg import JointState
from std_msgs.msg import Bool
from std_srvs.srv import Trigger


WHEELS = {
    'front_left_wheel_joint', 'front_right_wheel_joint',
    'rear_left_wheel_joint', 'rear_right_wheel_joint',
}


class Probe(Node):
    def __init__(self):
        super().__init__('sprint10_motion_probe')
        self.safe = self.joints = self.odom = self.status = None
        self.command = self.create_publisher(TwistStamped, '/cmd_vel/test', 10)
        estop_qos = QoSProfile(depth=1, reliability=ReliabilityPolicy.RELIABLE,
                               durability=DurabilityPolicy.TRANSIENT_LOCAL)
        self.estop = self.create_publisher(Bool, '/safety/estop', estop_qos)
        self.reset = self.create_client(Trigger, '/safety/reset')
        self.create_subscription(TwistStamped, '/cmd_vel/safe',
                                 lambda msg: setattr(self, 'safe', msg), 10)
        self.create_subscription(JointState, '/joint_states',
                                 lambda msg: setattr(self, 'joints', msg), 10)
        self.create_subscription(Odometry, '/odom/raw',
                                 lambda msg: setattr(self, 'odom', msg), 10)
        self.create_subscription(DiagnosticArray, '/safety/status', self.on_status, 10)

    def on_status(self, message):
        if message.status:
            self.status = message.status[0]

    def status_text(self):
        if self.status is None:
            return 'no diagnostics'
        values = {entry.key: entry.value for entry in self.status.values}
        return f'{self.status.message}: {values}'

    def wait(self, predicate, timeout=10.0, command_x=None):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if command_x is not None:
                self.publish(command_x)
            rclpy.spin_once(self, timeout_sec=0.02)
            if predicate():
                return
        raise AssertionError('Timed out waiting for mock safety condition')

    def publish(self, x=0.1):
        message = TwistStamped()
        message.header.frame_id = 'base_footprint'
        message.header.stamp = self.get_clock().now().to_msg()
        message.twist.linear.x = x
        self.command.publish(message)

    def stream(self, duration=0.4, x=0.1):
        deadline = time.monotonic() + duration
        while time.monotonic() < deadline:
            self.publish(x)
            rclpy.spin_once(self, timeout_sec=0.01)
            time.sleep(0.02)

    def moving(self):
        if self.joints is None or self.odom is None:
            return False
        wheel_velocity = {name: velocity for name, velocity in
                          zip(self.joints.name, self.joints.velocity)}
        return WHEELS <= wheel_velocity.keys() and \
            max(abs(wheel_velocity[name]) for name in WHEELS) > 0.5 and \
            abs(self.odom.twist.twist.linear.x) > 0.05

    def drivetrain_stopped(self):
        if self.joints is None or self.odom is None:
            return False
        wheel_velocity = {name: velocity for name, velocity in
                          zip(self.joints.name, self.joints.velocity)}
        return WHEELS <= wheel_velocity.keys() and \
            max(abs(wheel_velocity[name]) for name in WHEELS) < 0.10 and \
            abs(self.odom.twist.twist.linear.x) < 0.02

    def stopped(self):
        return self.drivetrain_stopped() and \
            (self.safe is None or self.safe.twist.linear.x == 0.0)

    def reset_latch(self):
        self.wait(self.reset.service_is_ready)
        future = self.reset.call_async(Trigger.Request())
        self.wait(future.done)
        return future.result()


class Rig:
    def __init__(self, path):
        self.path = path
        self.path.mkdir(parents=True, exist_ok=True)
        self.processes = []
        self.logs = []
        self.report = {}

    def start(self, label, command):
        log = (self.path / f'{label}-{time.monotonic_ns()}.log').open('w')
        process = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT,
                                   text=True, start_new_session=True, env=os.environ.copy())
        self.processes.append(process)
        self.logs.append(log)
        return process

    def start_safety(self):
        share = Path(get_package_share_directory('dgbot_safety'))
        return self.start('safety', [
            'ros2', 'run', 'dgbot_safety', 'command_safety', '--ros-args',
            '--params-file', str(share / 'config/safety.yaml'),
            '-p', 'allow_test_source:=true',
        ])

    @staticmethod
    def stop(process):
        if process.poll() is not None:
            return
        os.killpg(process.pid, signal.SIGINT)
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait(timeout=5)

    def close(self):
        for process in reversed(self.processes):
            self.stop(process)
        for log in self.logs:
            log.close()
        (self.path / 'summary.json').write_text(
            json.dumps(self.report, indent=2, sort_keys=True) + '\n')


@pytest.fixture
def rig(tmp_path, request):
    rclpy.init()
    probe = Probe()
    instance = Rig(
        Path(os.environ.get('DGBOT_VALIDATION_DIR', tmp_path)) / request.node.name)
    end = time.monotonic() + 1.0
    while time.monotonic() < end:
        rclpy.spin_once(probe, timeout_sec=0.02)
    assert probe.get_node_names() == ['sprint10_motion_probe'], 'Refuse occupied DDS domain'
    try:
        yield instance, probe
    finally:
        instance.close()
        probe.destroy_node()
        rclpy.try_shutdown()


def test_estop_source_loss_and_safety_restart_stop_mock_wheels(rig):
    instance, probe = rig
    backend = instance.start('mock', [
        'ros2', 'launch', 'dgbot_hardware', 'mock_control.launch.py'])
    safety = instance.start_safety()
    probe.wait(lambda: len(probe.get_publishers_info_by_topic('/cmd_vel/safe')) == 1, 15)
    probe.wait(lambda: probe.joints is not None and probe.odom is not None and
               'mecanum_drive_controller' in
               {item.node_name for item in
                probe.get_subscriptions_info_by_topic('/cmd_vel/safe')}, 15)
    probe.stream(0.6)
    probe.wait(probe.moving)

    started = time.monotonic()
    probe.estop.publish(Bool(data=True))
    probe.wait(probe.stopped, 1.0)
    estop_stop = time.monotonic() - started
    assert estop_stop <= 0.35
    probe.estop.publish(Bool(data=False))
    probe.stream(0.4)
    assert probe.stopped(), 'E-stop latch cleared without reset'
    assert probe.reset_latch().success
    probe.stream(0.5)
    probe.wait(probe.moving)

    started = time.monotonic()
    probe.wait(probe.stopped, 0.6)
    source_loss_stop = time.monotonic() - started
    assert source_loss_stop <= 0.40

    probe.stream(0.5)
    probe.wait(probe.moving)
    started = time.monotonic()
    instance.stop(safety)
    probe.wait(probe.drivetrain_stopped, 0.8)
    process_loss_stop = time.monotonic() - started
    assert process_loss_stop <= 0.65

    instance.start_safety()
    probe.safe = None
    probe.wait(lambda: probe.safe is not None and probe.stopped(), 10)
    probe.wait(lambda: 'command_safety' in
               {item.node_name for item in
                probe.get_subscriptions_info_by_topic('/cmd_vel/test')}, 5)
    time.sleep(0.4)
    rclpy.spin_once(probe, timeout_sec=0.05)
    assert probe.stopped(), 'Restart moved without a fresh command'
    try:
        # Observe recovery while fresh commands are still being sent. Waiting
        # only after a fixed stream conflates DDS rematching with source loss.
        probe.wait(probe.moving, 3, command_x=0.1)
    except AssertionError as error:
        raise AssertionError(f'Restart did not accept fresh command; {probe.status_text()}') from error
    assert backend.poll() is None
    instance.report.update(
        result='PASS', backend='mock_components/GenericSystem',
        estop_stop_wall_s=estop_stop,
        source_loss_stop_wall_s=source_loss_stop,
        safety_process_loss_stop_wall_s=process_loss_stop,
        latch_requires_reset=True, restart_requires_fresh_command=True,
    )
