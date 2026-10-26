"""Isolated DDS acceptance for Sprint 10; no Gazebo or physical hardware."""

import json
import math
import os
from pathlib import Path
import signal
import subprocess
import time

from ament_index_python.packages import get_package_share_directory
from diagnostic_msgs.msg import DiagnosticArray
from geometry_msgs.msg import TwistStamped
import pytest
import rclpy
from rclpy.duration import Duration
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
from rosgraph_msgs.msg import Clock
from std_msgs.msg import Bool
from std_srvs.srv import SetBool, Trigger


class Probe(Node):
    def __init__(self):
        super().__init__('sprint10_probe')
        self.safe = None
        self.status = None
        qos = QoSProfile(depth=10, reliability=ReliabilityPolicy.RELIABLE)
        self.create_subscription(TwistStamped, '/cmd_vel/safe', self._safe, qos)
        self.create_subscription(DiagnosticArray, '/safety/status', self._status, qos)
        self.nav = self.create_publisher(TwistStamped, '/cmd_vel/nav', qos)
        self.teleop = self.create_publisher(TwistStamped, '/cmd_vel/teleop', qos)
        self.test = self.create_publisher(TwistStamped, '/cmd_vel/test', qos)
        self.clock = self.create_publisher(Clock, '/clock', qos)
        estop_qos = QoSProfile(
            depth=1,
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.TRANSIENT_LOCAL,
        )
        self.estop = self.create_publisher(Bool, '/safety/estop', estop_qos)
        self.reset = self.create_client(Trigger, '/safety/reset')
        self.enable = self.create_client(SetBool, '/safety/set_enabled')

    def _safe(self, message):
        self.safe = message

    def _status(self, message):
        if message.status:
            self.status = message.status[0]

    def wait(self, predicate, timeout=5.0):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            rclpy.spin_once(self, timeout_sec=0.02)
            if predicate():
                return
        raise AssertionError('Timed out waiting for Sprint 10 condition')

    def publish(self, publisher, x=0.0, y=0.0, yaw=0.0, frame='base_footprint',
                stamp_offset=0.0, stamp=None):
        message = TwistStamped()
        message.header.frame_id = frame
        command_stamp = self.get_clock().now() + Duration(seconds=stamp_offset) \
            if stamp is None else stamp
        message.header.stamp = command_stamp.to_msg()
        message.twist.linear.x = x
        message.twist.linear.y = y
        message.twist.angular.z = yaw
        publisher.publish(message)

    def stream(self, publisher, duration=0.25, **command):
        deadline = time.monotonic() + duration
        while time.monotonic() < deadline:
            self.publish(publisher, **command)
            rclpy.spin_once(self, timeout_sec=0.01)
            time.sleep(0.02)

    def call(self, client, request):
        self.wait(client.service_is_ready)
        future = client.call_async(request)
        self.wait(future.done)
        return future.result()

    def value(self, key):
        if self.status is None:
            return None
        return {item.key: item.value for item in self.status.values}.get(key)


class Runtime:
    def __init__(self, path):
        self.path = path
        self.path.mkdir(parents=True, exist_ok=True)
        self.process = None
        self.log = None
        self.report = {}

    def start(self, heartbeat=False, use_sim_time=False, allow_test=False):
        share = Path(get_package_share_directory('dgbot_safety'))
        self.log = (self.path / f'safety-{time.monotonic_ns()}.log').open('w')
        self.process = subprocess.Popen(
            [
                'ros2', 'run', 'dgbot_safety', 'command_safety', '--ros-args',
                '--params-file', str(share / 'config/safety.yaml'),
                '-p', f'require_estop_heartbeat:={str(heartbeat).lower()}',
                '-p', f'allow_test_source:={str(allow_test).lower()}',
                '-p', f'use_sim_time:={str(use_sim_time).lower()}',
            ],
            stdout=self.log, stderr=subprocess.STDOUT, text=True,
            start_new_session=True, env=os.environ.copy(),
        )

    def stop(self):
        if self.process is not None and self.process.poll() is None:
            os.killpg(self.process.pid, signal.SIGINT)
            try:
                self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(self.process.pid, signal.SIGKILL)
                self.process.wait(timeout=5)
        if self.log is not None:
            self.log.close()
        self.process = None
        self.log = None

    def write_report(self):
        (self.path / 'summary.json').write_text(
            json.dumps(self.report, indent=2, sort_keys=True) + '\n')


@pytest.fixture
def rig(tmp_path, request):
    rclpy.init()
    probe = Probe()
    runtime = Runtime(
        Path(os.environ.get('DGBOT_VALIDATION_DIR', tmp_path)) / request.node.name)
    end = time.monotonic() + 1.0
    while time.monotonic() < end:
        rclpy.spin_once(probe, timeout_sec=0.02)
    assert probe.get_node_names() == ['sprint10_probe'], 'Refuse occupied DDS domain'
    try:
        yield runtime, probe
    finally:
        runtime.stop()
        runtime.write_report()
        probe.destroy_node()
        rclpy.try_shutdown()


def is_zero(message):
    return message is not None and message.twist.linear.x == 0.0 and \
        message.twist.linear.y == 0.0 and message.twist.angular.z == 0.0


def test_arbitration_estop_authority_timeout_and_restart(rig):
    runtime, probe = rig
    runtime.start()
    probe.wait(lambda: probe.safe is not None and probe.status is not None, 10)
    assert is_zero(probe.safe)

    probe.stream(probe.nav, x=0.10)
    probe.wait(lambda: probe.safe.twist.linear.x == pytest.approx(0.10))
    assert probe.value('selected_source') == 'navigation'

    deadline = time.monotonic() + 0.3
    while time.monotonic() < deadline:
        probe.publish(probe.nav, x=0.10)
        probe.publish(probe.teleop, x=-0.12)
        rclpy.spin_once(probe, timeout_sec=0.01)
        time.sleep(0.02)
    probe.wait(lambda: probe.safe.twist.linear.x == pytest.approx(-0.12))
    assert probe.value('selected_source') == 'teleop'

    probe.wait(lambda: is_zero(probe.safe), 1.0)
    probe.stream(probe.test, x=0.15)
    assert is_zero(probe.safe)
    assert int(probe.value('test_rejected')) > 0

    for kwargs in (
        {'x': 0.1, 'frame': 'odom'},
        {'x': math.nan},
        {'x': 0.21},
        {'x': 0.1, 'stamp_offset': -1.0},
        {'x': 0.1, 'stamp_offset': 1.0},
    ):
        probe.stream(probe.nav, duration=0.12, **kwargs)
        assert is_zero(probe.safe)

    probe.stream(probe.nav, x=0.1)
    probe.wait(lambda: probe.safe.twist.linear.x > 0)
    started = time.monotonic()
    probe.wait(lambda: is_zero(probe.safe), 0.6)
    command_timeout = time.monotonic() - started
    assert command_timeout <= 0.40

    probe.stream(probe.nav, x=0.1)
    stop = Bool(data=True)
    probe.estop.publish(stop)
    probe.wait(lambda: is_zero(probe.safe) and probe.value('estop_latched') == 'true')
    probe.estop.publish(Bool(data=False))
    probe.stream(probe.nav, x=0.1)
    assert is_zero(probe.safe), 'E-stop latch cleared without reset'
    reset = probe.call(probe.reset, Trigger.Request())
    assert reset.success
    assert is_zero(probe.safe), 'Reset reused a command received before reset'
    probe.stream(probe.nav, x=0.1)
    probe.wait(lambda: probe.safe.twist.linear.x > 0)
    disabled = SetBool.Request(data=False)
    assert probe.call(probe.enable, disabled).success
    probe.stream(probe.nav, x=0.1)
    assert is_zero(probe.safe)
    enabled = SetBool.Request(data=True)
    assert probe.call(probe.enable, enabled).success
    assert is_zero(probe.safe)
    probe.stream(probe.nav, x=0.1)
    probe.wait(lambda: probe.safe.twist.linear.x > 0)
    rogue = probe.create_publisher(TwistStamped, '/cmd_vel/safe', 10)
    probe.wait(lambda: probe.value('authority_fault_latched') == 'true', 3)
    denied = probe.call(probe.reset, Trigger.Request())
    assert not denied.success
    probe.destroy_publisher(rogue)
    probe.wait(lambda: probe.value('external_safe_publishers') == '0', 3)
    assert probe.call(probe.reset, Trigger.Request()).success
    assert is_zero(probe.safe)

    probe.stream(probe.nav, x=0.1)
    probe.wait(lambda: probe.safe.twist.linear.x > 0)
    runtime.stop()
    probe.wait(lambda: not probe.get_publishers_info_by_topic('/cmd_vel/safe'), 3)
    runtime.start()
    probe.safe = None
    probe.wait(lambda: probe.safe is not None and is_zero(probe.safe), 10)
    time.sleep(0.4)
    rclpy.spin_once(probe, timeout_sec=0.05)
    assert is_zero(probe.safe), 'Restart reused a volatile pre-restart command'
    probe.stream(probe.nav, x=0.1)
    probe.wait(lambda: probe.safe.twist.linear.x > 0)
    runtime.report.update(
        result='PASS',
        arbitration='test > teleop > navigation; test blocked in this profile',
        invalid_commands_rejected=True,
        command_timeout_wall_s=command_timeout,
        estop_latched_and_reset=True,
        operational_disable_requires_fresh_command=True,
        concurrent_safe_publisher_latched=True,
        restart_requires_fresh_command=True,
    )


def test_required_estop_heartbeat_fails_closed(rig):
    runtime, probe = rig
    runtime.start(heartbeat=True)
    probe.wait(lambda: probe.value('estop_latched') == 'true', 10)
    probe.estop.publish(Bool(data=False))
    assert probe.call(probe.reset, Trigger.Request()).success
    probe.stream(probe.nav, x=0.1)
    probe.wait(lambda: probe.safe.twist.linear.x > 0)
    probe.wait(lambda: is_zero(probe.safe) and probe.value('estop_latched') == 'true', 1.0)
    denied = probe.call(probe.reset, Trigger.Request())
    assert not denied.success and 'heartbeat' in denied.message.lower()
    runtime.report.update(
        result='PASS', required_estop_heartbeat=True,
        heartbeat_loss_latched=True, reset_refused_while_stale=True)


def test_test_profile_priority_and_fallback(rig):
    runtime, probe = rig
    runtime.start(allow_test=True)
    probe.wait(lambda: probe.safe is not None and probe.status is not None, 10)

    deadline = time.monotonic() + 0.3
    while time.monotonic() < deadline:
        probe.publish(probe.nav, x=0.10)
        probe.publish(probe.teleop, x=-0.12)
        probe.publish(probe.test, x=0.15)
        rclpy.spin_once(probe, timeout_sec=0.01)
        time.sleep(0.02)
    probe.wait(lambda: probe.safe.twist.linear.x == pytest.approx(0.15))
    assert probe.value('selected_source') == 'test'

    deadline = time.monotonic() + 0.35
    while time.monotonic() < deadline:
        probe.publish(probe.nav, x=0.10)
        probe.publish(probe.teleop, x=-0.12)
        rclpy.spin_once(probe, timeout_sec=0.01)
        time.sleep(0.02)
    probe.wait(lambda: probe.safe.twist.linear.x == pytest.approx(-0.12))
    assert probe.value('selected_source') == 'teleop'

    probe.stream(probe.nav, duration=0.35, x=0.10)
    probe.wait(lambda: probe.safe.twist.linear.x == pytest.approx(0.10))
    assert probe.value('selected_source') == 'navigation'
    runtime.report.update(
        result='PASS', priority=['test', 'teleop', 'navigation'],
        fallback_after_higher_priority_timeout=True)


def test_frozen_sim_clock_fails_closed_despite_live_commands(rig):
    runtime, probe = rig
    runtime.start(use_sim_time=True)
    sim_seconds = 10.0

    # Discovery/process startup is not the watchdog under test. Keep advancing
    # time until an actual nonzero safe output is observed, then freeze it.
    probe.wait(lambda: probe.clock.get_subscription_count() > 0 and
               probe.nav.get_subscription_count() > 0, 10)
    deadline = time.monotonic() + 5.0
    while time.monotonic() < deadline and not (
            probe.safe is not None and probe.safe.twist.linear.x > 0):
        sim_seconds += 0.02
        sim_time = rclpy.time.Time(seconds=sim_seconds)
        clock = Clock()
        clock.clock = sim_time.to_msg()
        probe.clock.publish(clock)
        probe.publish(probe.nav, x=0.1, stamp=sim_time)
        rclpy.spin_once(probe, timeout_sec=0.02)
        time.sleep(0.02)
    assert probe.safe is not None and probe.safe.twist.linear.x > 0, \
        'Safety never accepted commands with a progressing simulation clock'

    sim_time = rclpy.time.Time(seconds=sim_seconds)
    started = time.monotonic()
    deadline = started + 1.0
    while time.monotonic() < deadline and probe.value('clock_stalled') != 'true':
        clock = Clock()
        clock.clock = sim_time.to_msg()
        probe.clock.publish(clock)
        probe.publish(probe.nav, x=0.1, stamp=sim_time)
        rclpy.spin_once(probe, timeout_sec=0.02)
        time.sleep(0.02)
    elapsed = time.monotonic() - started
    probe.wait(lambda: is_zero(probe.safe) and probe.value('clock_stalled') == 'true')
    assert elapsed <= 0.60
    runtime.report.update(
        result='PASS', frozen_clock_with_live_commands_stopped=True,
        clock_stall_stop_wall_s=elapsed)
