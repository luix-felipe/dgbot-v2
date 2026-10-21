"""Finite Sprint 11 profile acceptance; isolated DDS/Gazebo, no real drivers."""

import json
import math
import os
from pathlib import Path
import signal
import subprocess
import time

from diagnostic_msgs.msg import DiagnosticArray
from geometry_msgs.msg import TwistStamped
import pytest
import rclpy
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile
from sensor_msgs.msg import JointState
from std_msgs.msg import Bool
from std_srvs.srv import Trigger


class Probe(Node):
    def __init__(self, sim):
        from rclpy.parameter import Parameter
        super().__init__('sprint11_probe', parameter_overrides=[Parameter('use_sim_time', value=sim)])
        self.ready = False
        self.state = self.safe = self.joints = None
        self.history = []
        qos = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)
        self.create_subscription(Bool, '/system/ready', lambda msg: setattr(self, 'ready', msg.data), qos)
        self.create_subscription(DiagnosticArray, '/system/diagnostics', self.on_status, qos)
        self.create_subscription(TwistStamped, '/cmd_vel/safe', lambda msg: setattr(self, 'safe', msg), 10)
        self.create_subscription(JointState, '/joint_states', lambda msg: setattr(self, 'joints', msg), 10)
        self.teleop = self.create_publisher(TwistStamped, '/cmd_vel/teleop', 10)
        self.estop = self.create_publisher(Bool, '/safety/estop', qos)
        self.shutdown_client = self.create_client(Trigger, '/system/shutdown')
        self.health = self.create_client(Trigger, '/system/health')
        self.arm = self.create_client(Trigger, '/system/arm')
        self.reset = self.create_client(Trigger, '/safety/reset')

    def on_status(self, msg):
        if msg.status:
            self.state = {item.key: item.value for item in msg.status[0].values}
            if not self.history or self.history[-1] != self.state:
                self.history.append(self.state)

    def wait(self, predicate, timeout=15):
        deadline = time.monotonic() + timeout
        next_status = time.monotonic() + 20
        while time.monotonic() < deadline:
            rclpy.spin_once(self, timeout_sec=0.02)
            if predicate():
                return
            if time.monotonic() > next_status:
                print(f'Waiting for bringup: ready={self.ready}, status={self.state}', flush=True)
                next_status += 20
        raise AssertionError(f'Bringup timeout: ready={self.ready}, status={self.state}')

    def call(self, client):
        self.wait(client.service_is_ready)
        future = client.call_async(Trigger.Request())
        self.wait(future.done)
        return future.result()

    def stream(self, duration=0.5):
        deadline = time.monotonic() + duration
        while time.monotonic() < deadline:
            message = TwistStamped()
            message.header.frame_id = 'base_footprint'
            message.header.stamp = self.get_clock().now().to_msg()
            message.twist.linear.x = 0.10
            self.teleop.publish(message)
            rclpy.spin_once(self, timeout_sec=0.01)
            time.sleep(0.02)

    def moving(self):
        return self.joints is not None and any(abs(v) > 0.5 for v in self.joints.velocity)


class Rig:
    def __init__(self, path, sim):
        self.path = path
        self.path.mkdir(parents=True, exist_ok=False)
        self.env = os.environ.copy()
        self.env.update(ROS_DOMAIN_ID=str(30+(os.getpid()+time.monotonic_ns()) % 150),
                        ROS_AUTOMATIC_DISCOVERY_RANGE='LOCALHOST',
                        GZ_PARTITION=f'dgbot_sprint11_{os.getpid()}_{time.monotonic_ns()}',
                        ROS_LOG_DIR=str(path/'ros'), XDG_CACHE_HOME=str(path/'cache'))
        self.env.pop('ROS_LOCALHOST_ONLY', None)
        os.environ.update(self.env)
        rclpy.init()
        self.probe = Probe(sim)
        self.processes = []
        self.logs = []
        self.report = {'result': 'FAIL'}

    def start(self, label, command):
        log = (self.path/f'{label}.log').open('w')
        self.logs.append(log)
        process = subprocess.Popen(command, env=self.env, stdout=log, stderr=subprocess.STDOUT,
                                   start_new_session=True)
        self.processes.append(process)
        return process

    def launch(self, mode, backend, **arguments):
        return self.start(mode, ['ros2', 'launch', 'dgbot_bringup', f'{mode}.launch.py',
                                f'backend:={backend}', 'gui:=false', 'headless:=true',
                                'launch_rviz:=false',
                                *[f'{key}:={value}' for key, value in arguments.items()]])

    def wait_ready(self, process, timeout=120):
        def ready():
            assert process.poll() is None, f'Launch exited early: see {self.path}'
            return self.probe.ready
        self.probe.wait(ready, timeout)

    def gazebo_pids(self):
        """Track the server itself, including children hidden by shell wrappers."""
        result = []
        expected = f'GZ_PARTITION={self.env["GZ_PARTITION"]}'.encode()
        for entry in Path('/proc').iterdir():
            if not entry.name.isdigit():
                continue
            try:
                if (entry/'comm').read_text().strip() != 'ruby':
                    continue
                if expected in (entry/'environ').read_bytes().split(b'\0'):
                    result.append(int(entry.name))
            except (OSError, ProcessLookupError):
                continue
        return result

    def close(self):
        for process in reversed(self.processes):
            for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGKILL):
                if process.poll() is not None:
                    break
                os.killpg(process.pid, sig)
                try:
                    process.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    continue
        self.report['diagnostic_history'] = self.probe.history
        (self.path/'summary.json').write_text(json.dumps(self.report, indent=2)+'\n')
        self.probe.destroy_node()
        rclpy.try_shutdown()
        for log in self.logs:
            log.close()


@pytest.fixture
def rig(tmp_path, request):
    sim = getattr(request, 'param', False)
    path = Path(os.environ.get('DGBOT_VALIDATION_DIR', str(tmp_path)))/request.node.name
    instance = Rig(path, sim)
    try:
        instance.probe.wait(lambda: len(instance.probe.get_node_names()) == 1, 3)
        yield instance
    finally:
        instance.close()


@pytest.mark.parametrize('mode,backend,rig', [
    ('description', 'mock', False), ('base', 'mock', False), ('base', 'sim', True),
    ('sim', 'sim', True), ('localization', 'sim', True),
    ('slam', 'sim', True), ('navigation', 'sim', True),
], indirect=['rig'])
def test_profile_ready_and_coordinated_shutdown(rig, mode, backend):
    probe = rig.probe
    launched = rig.launch(mode, backend)
    rig.wait_ready(launched)
    assert launched.poll() is None
    assert probe.call(probe.health).success
    safe_publishers = probe.get_publishers_info_by_topic('/cmd_vel/safe')
    if mode == 'description':
        assert not safe_publishers and not probe.get_publishers_info_by_topic('/clock')
    else:
        assert [entry.node_name for entry in safe_publishers] == ['command_safety']
        probe.wait(lambda: probe.safe is not None)
        assert probe.safe.twist.linear.x == 0.0
        assert len(probe.get_publishers_info_by_topic('/clock')) == (backend == 'sim')
    assert probe.call(probe.shutdown_client).success
    probe.wait(lambda: launched.poll() is not None, 30)
    assert launched.returncode == 0
    log = (rig.path/f'{mode}.log').read_text()
    assert 'STOPPED coordinated_shutdown_complete' in log
    if mode != 'description':
        steps = ['STOP_CONFIRMED', 'DEACTIVATED mecanum_drive_controller',
                 'DEACTIVATED joint_state_broadcaster', 'STOPPED']
        offsets = [log.index(item) for item in steps]
        assert offsets == sorted(offsets)
        assert any(item['drive_state'] == 'inactive' and item['broadcaster_state'] == 'inactive'
                   and item['state'] == 'stopped' for item in probe.history)
    assert not rig.gazebo_pids(), 'Gazebo survived its launch parent'
    rig.report.update(result='PASS', mode=mode, backend=backend,
                      ready=True, coordinated_shutdown=True, sole_safe_authority=True,
                      no_orphan_gazebo=True)


def test_mock_estop_recovery_and_shutdown_during_motion(rig):
    probe = rig.probe
    launched = rig.launch('base', 'mock')
    rig.wait_ready(launched, 45)
    probe.stream()
    probe.wait(probe.moving)
    probe.estop.publish(Bool(data=True))
    probe.wait(lambda: not probe.ready and probe.state['state'] == 'inhibited')
    probe.wait(lambda: not probe.moving())
    assert not probe.call(probe.arm).success
    probe.estop.publish(Bool(data=False))
    time.sleep(0.2)
    assert probe.call(probe.reset).success
    probe.stream()
    assert not probe.ready and not probe.moving()
    probe.wait(lambda: probe.state['reason'] == 'safety' or not probe.ready)
    assert probe.call(probe.arm).success
    probe.wait(lambda: probe.ready)
    probe.stream()
    probe.wait(probe.moving)
    assert probe.call(probe.shutdown_client).success
    probe.wait(lambda: launched.poll() is not None, 20)
    assert launched.returncode == 0
    rig.report.update(result='PASS', estop_inhibited=True, explicit_rearm_required=True,
                      shutdown_during_motion=True)


def test_duplicate_profile_refused_before_starting_second_backend(rig):
    launched = rig.launch('base', 'mock')
    rig.wait_ready(launched, 45)
    duplicate = rig.start('duplicate', ['ros2', 'launch', 'dgbot_bringup', 'base.launch.py',
                                       'backend:=mock'])
    rig.probe.wait(lambda: duplicate.poll() is not None, 15)
    assert duplicate.returncode != 0
    assert 'graph already occupied' in (rig.path/'duplicate.log').read_text()
    assert rig.probe.ready
    assert len(rig.probe.get_publishers_info_by_topic('/cmd_vel/safe')) == 1
    assert rig.probe.call(rig.probe.shutdown_client).success
    rig.probe.wait(lambda: launched.poll() is not None, 20)
    rig.report.update(result='PASS', duplicate_refused=True, original_healthy=True)


def test_startup_timeout_without_required_components(rig):
    process = rig.start('missing', ['ros2', 'run', 'dgbot_bringup', 'system_supervisor',
                                  '--ros-args', '-p', 'startup_timeout:=2.0'])
    rig.probe.wait(lambda: process.poll() is not None, 10)
    assert process.returncode != 0 and not rig.probe.ready
    assert not rig.probe.get_publishers_info_by_topic('/cmd_vel/safe')
    assert 'startup_timeout' in (rig.path/'missing.log').read_text()
    rig.report.update(result='PASS', missing_components_never_ready=True)
