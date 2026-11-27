"""Owned local DDS/action fixtures. No robot graph, drivers, wheels or Nav2 motion.

The fake action server deliberately keeps generating intent after its client
dies: only the independently expiring lease may authorize the synthetic gate.
"""
from contextlib import contextmanager, ExitStack
import os
import json
import hashlib
from pathlib import Path
import sys
import signal
import subprocess
import threading
import time

import pytest
import rclpy
from ament_index_python.packages import get_package_prefix, get_package_share_directory
from diagnostic_msgs.msg import DiagnosticArray, DiagnosticStatus, KeyValue
from geometry_msgs.msg import TransformStamped, TwistStamped
from nav2_msgs.action import NavigateToPose
from nav_msgs.msg import Odometry
from rclpy.action import ActionServer, CancelResponse, GoalResponse
from rclpy.callback_groups import ReentrantCallbackGroup
from rclpy.context import Context
from rclpy.executors import MultiThreadedExecutor
from rclpy.qos import DurabilityPolicy, QoSProfile, qos_profile_sensor_data
from sensor_msgs.msg import Imu
from rosgraph_msgs.msg import Clock
from std_msgs.msg import Bool
from std_srvs.srv import SetBool, Trigger
from tf2_msgs.msg import TFMessage

from dgbot_navigation.offline import load_policy
from dgbot_sensors import bench

sys.path.insert(0, str(Path(__file__).resolve().parents[4]/'scripts'))
from analyze_timing import analyze as analyze_timing

PREFIX = '/autonomy/offline'
COMPONENTS = ('wheel_odometry', 'imu', 'ekf', 'scan', 'tf_local', 'tf_global', 'global_localization', 'lifecycle')


class Rig:
    def __init__(self, node, artifacts):
        self.node = node; self.artifacts = artifacts
        self.ready = False; self.status = None; self.lease = None; self.output = None
        self.outputs = []; self.sequence = 0; self.manual_lease = False; self.freeze = None
        self.last_acquired = 0; self.phase = 'IDLE'; self.goal = ''; self.stop = False
        self.active_goals = 0; self.intent_count = 0; self.goal_hold = 0.25; self.accept_delay = 0.0
        self.accepted_total = 0; self.canceled_total = 0
        self.requested_total = 0; self.rejected_total = 0; self.cancel_requests = 0
        self.reject_at = None; self.cancel_response = CancelResponse.ACCEPT
        self.result_mode = 'success'; self.completed_total = 0
        self.release_result = None
        self.events = []; self.born = time.monotonic(); self.process_counts = {}
        self.server_errors = []
        self.bad_provenance = False
        self.data = None; self.intents = None
        self.leases = None
        qos = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)
        node.create_subscription(Bool, PREFIX+'/ready', lambda msg: setattr(self, 'ready', msg.data), qos)
        node.create_subscription(DiagnosticArray, PREFIX+'/status', self.on_status, 10)
        node.create_subscription(DiagnosticArray, PREFIX+'/mission/lease', self.on_lease, 10)
        node.create_subscription(TwistStamped, PREFIX+'/approved_intent', self.on_output, 10)
        self.executor = MultiThreadedExecutor(num_threads=4, context=node.context)
        self.executor.add_node(node)
        self.thread = threading.Thread(target=self.executor.spin, daemon=True); self.thread.start()

    def on_status(self, msg):
        if msg.status:
            if self.status is None or self.status.message != msg.status[0].message:
                self.record('guard', reason=msg.status[0].message)
            self.status = msg.status[0]

    def record(self, kind, **values):
        self.events.append(dict(wall_s=time.monotonic()-self.born, kind=kind, **values))

    def on_lease(self, msg):
        if msg.status:
            fields = dict((v.key, v.value) for v in msg.status[0].values)
            previous = self.lease
            if previous is None or previous.status[0].message != msg.status[0].message or \
                    dict((v.key, v.value) for v in previous.status[0].values).get('goal_id') != fields.get('goal_id'):
                self.record('lease', phase=msg.status[0].message, goal_id=fields.get('goal_id'))
        self.lease = msg

    @staticmethod
    def is_zero(msg):
        return msg is not None and all(value == 0.0 for vector in (msg.twist.linear, msg.twist.angular)
                                       for value in (vector.x, vector.y, vector.z))

    def on_output(self, msg):
        if self.output is None or self.is_zero(self.output) != self.is_zero(msg):
            self.record('output', zero=self.is_zero(msg))
        self.output = msg; self.outputs.append(msg)
        self.outputs = self.outputs[-500:]

    def tick(self):
        if self.data is None:
            self.data = self.node.create_publisher(DiagnosticArray, PREFIX+'/evidence', 10)
        now = self.node.get_clock().now(); acquired = now.nanoseconds
        report = DiagnosticArray(); report.header.stamp = now.to_msg()
        for name in COMPONENTS:
            value = self.last_acquired if name == self.freeze else acquired
            status = DiagnosticStatus(name=name, hardware_id='wrong' if self.bad_provenance else 'synthetic-autonomy-v1')
            status.values = [KeyValue(key='acquisition_ns', value=str(value))]
            report.status.append(status)
        self.data.publish(report)
        if self.freeze is None:
            self.last_acquired = acquired
        if self.manual_lease:
            if self.leases is None:
                self.leases = self.node.create_publisher(DiagnosticArray, PREFIX+'/mission/lease', 10)
            self.sequence += 1
            report = DiagnosticArray(); report.header.stamp = now.to_msg()
            status = DiagnosticStatus(name='dgbot_navigation/mission_lease', hardware_id='synthetic-autonomy-v1', message=self.phase)
            status.values = [KeyValue(key=key, value=value) for key, value in {
                'sequence': str(self.sequence), 'goal_id': self.goal,
                'map_id': 'synthetic-map-v1', 'session_id': 'synthetic-aba-v1'}.items()]
            report.status = [status]; self.leases.publish(report)

    def wait(self, predicate, timeout=10, feed=True):
        deadline = time.monotonic()+timeout
        while time.monotonic() < deadline:
            if feed:
                self.tick()
            if predicate():
                return
            time.sleep(0.025)
        raise AssertionError(f'Timeout: ready={self.ready}, status={self.status}')

    def call(self, name, request, success=True):
        if name == 'set_enabled' and request.data and success:
            self.wait(lambda: self.status is not None and self.status.message == 'disarmed')
        service_type = SetBool if isinstance(request, SetBool.Request) else Trigger
        client = self.node.create_client(service_type, PREFIX+'/'+name)
        self.wait(client.service_is_ready)
        future = client.call_async(request); self.wait(future.done)
        assert future.result().success is success, future.result().message
        self.record('service', name=name, success=future.result().success)
        self.node.destroy_client(client)
        return future.result()

    def moving(self):
        return self.output is not None and abs(self.output.twist.linear.y) > 0.01

    def start_mission(self):
        self.wait(lambda: self.lease is not None and self.status is not None)
        self.wait(lambda: self.intents.get_subscription_count() > 0)
        self.call('set_enabled', SetBool.Request(data=True)); self.wait(lambda: self.ready)
        self.call('mission/start', Trigger.Request())

    def assert_terminal(self, phase):
        self.wait(lambda: self.lease is not None and self.lease.status[0].message == phase)
        self.wait(lambda: not self.ready and self.is_zero(self.output))
        # Observe an interval, not just a possibly stale single zero message.
        observed = time.monotonic()-self.born
        until = time.monotonic()+0.35
        self.wait(lambda: time.monotonic() >= until)
        assert self.lease.status[0].message == phase
        assert not self.ready and self.is_zero(self.output)
        assert not any(event['kind'] == 'output' and not event['zero'] and event['wall_s'] >= observed
                       for event in self.events)
        self.call('mission/start', Trigger.Request(), success=False)
        self.call('mission/cancel', Trigger.Request(), success=False)

    def server(self):
        self.intents = self.node.create_publisher(TwistStamped, PREFIX+'/intent', 10)
        def accept(goal):
            self.requested_total += 1
            self.record('goal_request', number=self.requested_total)
            if self.accept_delay:
                time.sleep(self.accept_delay)
            assert goal.pose.header.frame_id == 'fixture_map'
            if self.requested_total == self.reject_at:
                self.rejected_total += 1
                self.record('goal_rejected', number=self.requested_total)
                return GoalResponse.REJECT
            return GoalResponse.ACCEPT

        def execute(handle):
            self.active_goals += 1; self.accepted_total += 1
            identifier = bytes(handle.goal_id.uuid).hex()
            self.record('goal_accepted', goal_id=identifier)
            start = time.monotonic(); matching_since = None
            try:
                while not self.stop:
                    if self.release_result is None and time.monotonic()-start >= self.goal_hold:
                        break
                    if handle.is_cancel_requested:
                        handle.canceled(); self.canceled_total += 1
                        self.record('goal_canceled', goal_id=identifier)
                        return NavigateToPose.Result()
                    lease = self.lease
                    matching = lease and lease.status[0].message == 'ACTIVE' and \
                        dict((v.key, v.value) for v in lease.status[0].values).get('goal_id') == identifier
                    if matching and matching_since is None:
                        matching_since = time.monotonic()
                    if matching_since is not None and time.monotonic()-matching_since > 0.06:
                        msg = TwistStamped(); msg.header.frame_id = 'fixture_base'
                        msg.header.stamp = self.node.get_clock().now().to_msg(); msg.twist.linear.y = 0.1
                        self.intents.publish(msg); self.intent_count += 1
                        if self.release_result is not None and self.release_result.is_set():
                            break
                    time.sleep(0.025)
                result = NavigateToPose.Result()
                if self.stop or self.result_mode == 'abort':
                    handle.abort()
                else:
                    handle.succeed()
                    if self.result_mode == 'error_code':
                        result.error_code = 1  # Arbitrary nonzero fixture error, not a Nav2 error enum.
                        result.error_msg = 'synthetic failure with SUCCEEDED transport status'
                self.completed_total += 1
                self.record('goal_result', goal_id=identifier, mode=self.result_mode,
                            error_code=result.error_code, transport_status=int(handle.status))
                return result
            except Exception as error:
                self.server_errors.append(repr(error))
                raise
            finally:
                self.active_goals -= 1

        def cancel(handle):
            self.cancel_requests += 1
            self.record('cancel_request', goal_id=bytes(handle.goal_id.uuid).hex(),
                        accepted=self.cancel_response == CancelResponse.ACCEPT)
            return self.cancel_response

        self.action = ActionServer(self.node, NavigateToPose, PREFIX+'/navigate_to_pose', execute,
                                  callback_group=ReentrantCallbackGroup(), goal_callback=accept,
                                  cancel_callback=cancel)

    def close(self):
        self.stop = True
        self.executor.shutdown(timeout_sec=5); self.thread.join(timeout=5)
        # Node.destroy_node() does not destroy action waitables in Jazzy.
        # Retaining one leaks DDS endpoints into the next strict preflight.
        if hasattr(self, 'action'):
            self.action.destroy()
        (self.artifacts/'mission-events.json').write_text(json.dumps({
            'physical_release': False, 'events': self.events, 'server_errors': self.server_errors,
            'ros_domain_id': os.environ['ROS_DOMAIN_ID'],
            'goal_requests': self.requested_total, 'accepted_goals': self.accepted_total,
            'rejected_goals': self.rejected_total, 'cancel_requests': self.cancel_requests,
            'canceled_goals': self.canceled_total, 'completed_goals': self.completed_total,
        }, indent=2)+'\n')
        assert not self.thread.is_alive(), 'Fixture executor did not terminate'
        assert not self.server_errors, self.server_errors

    @contextmanager
    def process(self, name, changes=None, package='dgbot_navigation', remaps=()):
        policy = load_policy(Path(get_package_share_directory('dgbot_navigation'))/'config/offline_autonomy.yaml')
        params = dict(policy.get(name, {})); params.update(changes or {})
        binary = Path(get_package_prefix(package))/'lib'/package/name
        command = [str(binary), '--ros-args', '-r', '__ns:='+PREFIX]
        for key, value in params.items():
            command += ['-p', f'{key}:={str(value).lower() if isinstance(value, bool) else value}']
        for rule in remaps:
            command += ['-r', rule]
        number = self.process_counts.get(name, 0)+1; self.process_counts[name] = number
        filename = name + (f'.{number}' if number > 1 else '') + '.log'
        with (self.artifacts/filename).open('w') as log:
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


@pytest.fixture
def rig(monkeypatch, tmp_path):
    # Reserve a separate fixture range below the Linux ephemeral ports.
    monkeypatch.setenv('ROS_DOMAIN_ID', str(85+os.getpid()%15))
    monkeypatch.setenv('ROS_AUTOMATIC_DISCOVERY_RANGE', 'LOCALHOST')
    monkeypatch.delenv('ROS_LOCALHOST_ONLY', raising=False)
    monkeypatch.setenv('FASTDDS_BUILTIN_TRANSPORTS', 'UDPv4')
    artifacts = Path(os.environ.get('DGBOT_VALIDATION_DIR', str(tmp_path)))/tmp_path.name
    artifacts.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv('ROS_LOG_DIR', str(artifacts/'ros'))
    previous_locks = len(bench._locks)

    def release_owned_locks():
        for lock in bench._locks[previous_locks:]:
            lock.close()
        del bench._locks[previous_locks:]

    # Register cleanup before preflight: discovery failure must not retain a
    # lock and turn all subsequent cases into misleading setup errors.
    with ExitStack() as cleanup:
        cleanup.callback(release_owned_locks)
        bench.preflight(require_empty=True)
        context = Context(); rclpy.init(args=[], context=context)
        cleanup.callback(rclpy.shutdown, context=context)
        node = rclpy.create_node('autonomy_acceptance_fixture', context=context, use_global_arguments=False)
        cleanup.callback(node.destroy_node)
        rig = Rig(node, artifacts)
        cleanup.callback(rig.close)
        yield rig


def test_explicit_start_aba_and_terminal_zero(rig):
    rig.server(); rig.goal_hold = 0.35
    with rig.process('offline_navigation_guard'), rig.process('offline_mission_runner'):
        rig.wait(lambda: rig.lease is not None and rig.status is not None)
        assert not rig.ready and rig.active_goals == 0
        rig.call('mission/start', Trigger.Request(), success=False)
        rig.call('set_enabled', SetBool.Request(data=True)); rig.wait(lambda: rig.ready)
        rig.call('mission/start', Trigger.Request())
        rig.wait(rig.moving)
        rig.wait(lambda: rig.lease.status[0].message == 'COMPLETE')
        rig.wait(lambda: not rig.ready and rig.output.twist.linear.y == 0)
        assert rig.intent_count > 0
        assert dict((v.key, v.value) for v in rig.status.values)['physical_release'] == 'false'


def test_complete_offline_launch_starts_disarmed_and_idle(rig):
    for descriptor in bench._locks:
        descriptor.close()
    bench._locks.clear()
    with (rig.artifacts/'offline-launch.log').open('w') as log:
        process = subprocess.Popen(['ros2', 'launch', 'dgbot_navigation', 'autonomy_offline.launch.py'],
                                   stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        try:
            rig.wait(lambda: rig.status is not None and rig.lease is not None, feed=False)
            assert not rig.ready and rig.lease.status[0].message == 'IDLE'
            assert rig.active_goals == 0 and not rig.moving()
            published = {name for name, _ in rig.node.get_topic_names_and_types()}
            assert not published.intersection({'/cmd_vel/safe', '/cmd_vel/nav', '/system/ready', '/odom/raw', '/joint_states'})
            os.killpg(process.pid, signal.SIGINT)
            assert process.wait(timeout=10) == 0
        finally:
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGINT)
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL); process.wait(timeout=5)


def test_client_death_expires_lease_while_action_keeps_intent(rig):
    rig.server(); rig.goal_hold = 10
    with rig.process('offline_navigation_guard'), rig.process('offline_mission_runner') as client:
        rig.start_mission(); rig.wait(rig.moving)
        os.killpg(client.pid, signal.SIGKILL); client.wait(timeout=5)
        intents = rig.intent_count
        rig.wait(lambda: rig.status.message == 'mission_lease_expired', timeout=2)
        rig.wait(lambda: rig.output.twist.linear.y == 0)
        rig.wait(lambda: rig.intent_count > intents+3)
        assert rig.active_goals == 1 and not rig.ready


def test_acquisition_freeze_fault_is_not_repaired_by_new_envelopes(rig):
    rig.manual_lease = True
    with rig.process('offline_navigation_guard'):
        rig.wait(lambda: rig.status is not None)
        rig.call('set_enabled', SetBool.Request(data=True)); rig.wait(lambda: rig.ready)
        rig.freeze = 'imu'
        rig.wait(lambda: rig.status.message == 'invalid_evidence:imu')
        rig.freeze = None
        rig.wait(lambda: not rig.ready)
        rig.call('set_enabled', SetBool.Request(data=True), success=False)
        rig.call('reset', Trigger.Request())
        assert not rig.ready
        rig.call('set_enabled', SetBool.Request(data=True)); rig.wait(lambda: rig.ready)


def test_wrong_map_provenance_and_invalid_modes_are_rejected(rig):
    with rig.process('offline_navigation_guard', {'source_mode': 'real'}) as process:
        assert process.wait(timeout=10) == 2
    with rig.process('offline_mission_runner', {'use_sim_time': True}) as process:
        assert process.wait(timeout=10) == 2
    rig.manual_lease = True; rig.bad_provenance = True
    with rig.process('offline_navigation_guard'):
        rig.wait(lambda: rig.status is not None and rig.status.message == 'malformed_or_wrong_provenance_evidence')
        assert not rig.ready


def test_cancel_and_late_goal_acceptance_cannot_resurrect_mission(rig):
    rig.server(); rig.accept_delay = 0.6; rig.goal_hold = 0.5
    with rig.process('offline_navigation_guard'), rig.process('offline_mission_runner'):
        rig.wait(lambda: rig.lease is not None)
        rig.call('set_enabled', SetBool.Request(data=True)); rig.wait(lambda: rig.ready)
        rig.call('mission/start', Trigger.Request()); rig.call('mission/cancel', Trigger.Request())
        rig.wait(lambda: rig.lease.status[0].message == 'CANCELLED')
        rig.wait(lambda: not rig.ready and rig.active_goals == 0)
        until = time.monotonic()+0.9
        rig.wait(lambda: time.monotonic() >= until)
        assert rig.lease.status[0].message == 'CANCELLED'
        assert rig.accepted_total == 1 and rig.canceled_total == 1
        assert not rig.ready and rig.output.twist.linear.y == 0


@pytest.mark.parametrize('reject_at', [1, 2], ids=['first_goal', 'second_goal'])
def test_rejected_goal_faults_without_sending_the_remaining_route(rig, reject_at):
    rig.reject_at = reject_at; rig.server()
    with rig.process('offline_navigation_guard'), rig.process('offline_mission_runner'):
        rig.start_mission()
        rig.assert_terminal('FAULT')
        assert rig.requested_total == reject_at and rig.rejected_total == 1
        assert rig.accepted_total == reject_at-1
        assert rig.status.message == 'mission_reported_failure'


@pytest.mark.parametrize('mode', ['abort', 'error_code'])
def test_abort_or_nonzero_result_faults_without_advancing_route(rig, mode):
    rig.result_mode = mode
    rig.release_result = threading.Event()
    rig.server()
    with rig.process('offline_navigation_guard'), rig.process('offline_mission_runner'):
        rig.start_mission(); rig.wait(rig.moving)
        # Trigger the action result only after the guard has accepted intent.
        # The server publishes fresh intent just before returning that result.
        rig.release_result.set()
        rig.assert_terminal('FAULT')
        assert rig.completed_total == 1 and rig.requested_total == 1
        assert rig.status.message == 'mission_reported_failure'


def test_missing_action_server_refuses_start_and_keeps_idle_zero(rig):
    with rig.process('offline_navigation_guard'), rig.process('offline_mission_runner'):
        rig.wait(lambda: rig.lease is not None)
        rig.call('set_enabled', SetBool.Request(data=True)); rig.wait(lambda: rig.ready)
        rig.call('mission/start', Trigger.Request(), success=False)
        until = time.monotonic()+0.4
        rig.wait(lambda: time.monotonic() >= until)
        assert rig.lease.status[0].message == 'IDLE'
        assert rig.ready and rig.is_zero(rig.output) and rig.requested_total == 0
        rig.call('mission/cancel', Trigger.Request(), success=False)


def test_acceptance_after_goal_timeout_is_canceled_without_leaving_fault(rig):
    rig.accept_delay = 0.7; rig.goal_hold = 1.5; rig.server()
    with rig.process('offline_navigation_guard'), \
            rig.process('offline_mission_runner', {'goal_timeout': 0.3, 'mission_timeout': 2.0}):
        rig.start_mission()
        rig.wait(lambda: rig.lease.status[0].message == 'FAULT')
        rig.wait(lambda: rig.canceled_total == 1)
        rig.assert_terminal('FAULT')
        assert rig.accepted_total == 1 and rig.requested_total == 1
        assert not any(event['kind'] == 'lease' and event['phase'] == 'ACTIVE' for event in rig.events)


@pytest.mark.parametrize('deadline,goal_timeout,mission_timeout,hold,goals', [
    ('goal', 0.6, 3.0, 1.2, 1),
    ('mission', 1.2, 1.5, 0.9, 2),
], ids=['goal_deadline', 'whole_mission_deadline'])
def test_deadline_fault_survives_rejected_cancel_and_late_success(
        rig, deadline, goal_timeout, mission_timeout, hold, goals):
    rig.goal_hold = hold; rig.cancel_response = CancelResponse.REJECT; rig.server()
    params = {'goal_timeout': goal_timeout, 'mission_timeout': mission_timeout}
    with rig.process('offline_navigation_guard'), rig.process('offline_mission_runner', params):
        rig.start_mission(); rig.wait(rig.moving)
        rig.wait(lambda: rig.lease.status[0].message == 'FAULT')
        assert rig.accepted_total == goals, f'Wrong deadline triggered: {deadline}'
        rig.wait(lambda: rig.cancel_requests >= 1)
        intents = rig.intent_count
        rig.wait(lambda: rig.intent_count > intents+2)
        rig.wait(lambda: rig.completed_total == goals)
        rig.assert_terminal('FAULT')
        assert rig.canceled_total == 0 and rig.requested_total == goals
        assert rig.status.message == 'mission_reported_failure'


def test_cancel_request_is_not_stop_confirmation_or_permission_for_late_success(rig):
    rig.goal_hold = 1.2; rig.cancel_response = CancelResponse.REJECT; rig.server()
    with rig.process('offline_navigation_guard'), rig.process('offline_mission_runner'):
        rig.start_mission(); rig.wait(rig.moving)
        rig.call('mission/cancel', Trigger.Request())
        rig.wait(lambda: rig.cancel_requests == 1)
        intents = rig.intent_count
        rig.wait(lambda: rig.intent_count > intents+3)
        assert rig.active_goals == 1 and rig.canceled_total == 0
        rig.assert_terminal('CANCELLED')
        rig.wait(lambda: rig.completed_total == 1)
        rig.assert_terminal('CANCELLED')
        assert rig.requested_total == 1


def test_loss_of_ready_cancels_active_goal_without_auto_rearm(rig):
    rig.goal_hold = 4.0; rig.server()
    with rig.process('offline_navigation_guard'), rig.process('offline_mission_runner'):
        rig.start_mission(); rig.wait(rig.moving)
        rig.call('set_enabled', SetBool.Request(data=False))
        rig.wait(lambda: rig.canceled_total == 1)
        rig.assert_terminal('FAULT')
        assert rig.requested_total == 1
        rig.call('set_enabled', SetBool.Request(data=True), success=False)


def test_frozen_guard_expires_ready_while_client_lease_still_advances(rig):
    rig.goal_hold = 4.0; rig.server()
    with rig.process('offline_navigation_guard') as guard, rig.process('offline_mission_runner'):
        rig.start_mission(); rig.wait(rig.moving)
        os.killpg(guard.pid, signal.SIGSTOP)
        try:
            rig.wait(lambda: rig.lease.status[0].message == 'FAULT', timeout=2)
            rig.wait(lambda: rig.canceled_total == 1)
            # The frozen guard cannot publish a new zero. Do not report its
            # last received output as a confirmed stop while it is suspended.
            assert guard.poll() is None and rig.moving()
        finally:
            os.killpg(guard.pid, signal.SIGCONT)
        rig.assert_terminal('FAULT')
        assert rig.requested_total == 1


def test_restarted_client_cannot_reset_the_guard_or_resume_old_goal(rig):
    rig.goal_hold = 10.0; rig.server()
    with rig.process('offline_navigation_guard'), rig.process('offline_mission_runner') as first:
        rig.start_mission(); rig.wait(rig.moving)
        os.killpg(first.pid, signal.SIGKILL); first.wait(timeout=5)
        rig.wait(lambda: rig.status.message == 'mission_lease_expired')
        rig.wait(lambda: rig.is_zero(rig.output))
        with rig.process('offline_mission_runner'):
            rig.wait(lambda: rig.lease.status[0].message == 'IDLE')
            # A fresh publisher/IDLE is not a healthy continuation of the old
            # session. This deliberate identity change requires full restart.
            rig.call('reset', Trigger.Request(), success=False)
            rig.call('set_enabled', SetBool.Request(data=True), success=False)
            rig.call('mission/start', Trigger.Request(), success=False)
            intents = rig.intent_count
            rig.wait(lambda: rig.intent_count > intents+3)
            assert rig.accepted_total == 1 and rig.active_goals == 1
            assert not rig.ready and rig.is_zero(rig.output)
            assert (rig.artifacts/'offline_mission_runner.2.log').exists()


@pytest.mark.parametrize('mode', ['localization', 'mapping', 'navigation', 'mission'])
def test_physical_launches_fail_before_starting_processes(rig, mode):
    entry = Path(__file__).resolve().parents[4]/f'src/system/bringup/launch/{mode}_real.launch.py'
    result = subprocess.run(['ros2', 'launch', str(entry)], capture_output=True, text=True, timeout=15)
    (rig.artifacts/'physical-gate.log').write_text(result.stdout+result.stderr)
    assert result.returncode != 0 and f'{mode}_real blocked' in result.stdout+result.stderr
    assert 'process started with pid' not in result.stdout+result.stderr


def test_localization_monitor_rejects_frozen_acquisition_with_live_callbacks(rig):
    node = rig.node; state = {'healthy': False, 'report': None}
    node.create_subscription(Bool, PREFIX+'/localization/healthy', lambda msg: state.update(healthy=msg.data),
                             QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL))
    node.create_subscription(DiagnosticArray, PREFIX+'/localization/diagnostics',
                             lambda msg: state.update(report=msg), 10)
    raw = node.create_publisher(Odometry, PREFIX+'/odom/raw', 10)
    filtered = node.create_publisher(Odometry, PREFIX+'/odometry/filtered', 10)
    imu = node.create_publisher(Imu, PREFIX+'/imu/data', qos_profile_sensor_data)
    tf = node.create_publisher(TFMessage, PREFIX+'/tf', 10)
    params = {'use_sim_time': False, 'odometry_topic': PREFIX+'/odom/raw',
              'filtered_topic': PREFIX+'/odometry/filtered', 'imu_topic': PREFIX+'/imu/data',
              'odom_frame': 'fixture_odom', 'base_frame': 'fixture_base', 'imu_frame': 'fixture_imu'}
    remaps = ('/diagnostics:='+PREFIX+'/localization/diagnostics',
              '/localization/healthy:='+PREFIX+'/localization/healthy', '/tf:='+PREFIX+'/tf')
    with rig.process('localization_health_monitor', params, package='dgbot_localization', remaps=remaps):
        frozen = None
        until = time.monotonic()+8
        while time.monotonic() < until and not state['healthy']:
            stamp = node.get_clock().now().to_msg()
            odom = Odometry(); odom.header.frame_id = 'fixture_odom'; odom.child_frame_id = 'fixture_base'
            odom.header.stamp = stamp; odom.pose.pose.orientation.w = 1.0
            odom.twist.covariance[0] = 0.02; odom.twist.covariance[7] = 0.08
            message = Imu(); message.header.frame_id = 'fixture_imu'; message.header.stamp = stamp
            message.angular_velocity_covariance[0] = message.angular_velocity_covariance[8] = 0.01
            edge = TransformStamped(); edge.header.frame_id = 'fixture_odom'; edge.child_frame_id = 'fixture_base'
            edge.header.stamp = stamp; edge.transform.rotation.w = 1.0
            raw.publish(odom); filtered.publish(odom); imu.publish(message); tf.publish(TFMessage(transforms=[edge]))
            frozen = stamp; time.sleep(0.025)
        assert state['healthy'] and frozen is not None
        until = time.monotonic()+3
        while time.monotonic() < until:
            stamp = node.get_clock().now().to_msg(); odom.header.stamp = stamp; edge.header.stamp = stamp
            message.header.stamp = frozen
            raw.publish(odom); filtered.publish(odom); imu.publish(message); tf.publish(TFMessage(transforms=[edge]))
            report = state['report']
            if report and any(s.name.endswith('/imu') and s.message == 'acquisition_not_advancing' for s in report.status):
                break
            time.sleep(0.025)
        assert not state['healthy']
        assert any(s.name.endswith('/imu') and s.message == 'acquisition_not_advancing' for s in state['report'].status)
        values = [{item.key: item.value for item in s.values} for s in state['report'].status]
        assert len({item['decision_sequence'] for item in values}) == 1
        assert all(item['decision_healthy'] == 'false' for item in values)
        imu_values = next({v.key: v.value for v in s.values} for s in state['report'].status if s.name.endswith('/imu'))
        assert int(imu_values['accepted_stamp_ns']) == frozen.sec*10**9+frozen.nanosec
        assert int(imu_values['accepted_count']) > 0


def trace_rows(path):
    if not path.exists():
        return []
    # A live regular-file write may be observed between partial writes.
    return [json.loads(line) for line in path.read_bytes().split(b'\n')[:-1]]


def recorder_params(rig, **overrides):
    params = dict(source_mode='fixture', output_file=str(rig.artifacts/'timing.jsonl'), duration_s=20.0)
    for name in ('clock', 'wheel_odometry', 'imu', 'ekf_output', 'scan', 'tf', 'diagnostics',
                 'system_diagnostics', 'localization_healthy', 'navigation_ready', 'system_ready'):
        params[name+'_topic'] = PREFIX+'/timing/'+name
    params.update(overrides)
    return params


def test_passive_trace_distinguishes_clock_progress_and_late_diagnostic(rig):
    params = recorder_params(rig)
    path = Path(params['output_file'])
    clock = rig.node.create_publisher(Clock, params['clock_topic'], 10)
    imu = rig.node.create_publisher(Imu, params['imu_topic'], qos_profile_sensor_data)
    ready = rig.node.create_publisher(Bool, params['localization_healthy_topic'],
        QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL))
    diagnostic = rig.node.create_publisher(DiagnosticArray, params['diagnostics_topic'], 10)
    with rig.process('timing_recorder', params, package='dgbot_localization'):
        rig.wait(lambda: any(row.get('event') == 'observer_ready' for row in trace_rows(path)))
        rig.wait(lambda: all(pub.get_subscription_count() for pub in (clock, imu, ready, diagnostic)))
        rig.wait(lambda: ('timing_recorder', PREFIX) in rig.node.get_node_names_and_namespaces())
        assert rig.node.get_publisher_names_and_types_by_node('timing_recorder', PREFIX) == []
        assert rig.node.get_client_names_and_types_by_node('timing_recorder', PREFIX) == []
        assert rig.node.get_service_names_and_types_by_node('timing_recorder', PREFIX) == []
        message = Clock(); message.clock.sec = 100
        sample = Imu(); sample.header.stamp.sec = 100
        clock.publish(message); imu.publish(sample); ready.publish(Bool(data=True))
        rig.wait(lambda: any(row.get('event') == 'readiness' and row.get('value') is True for row in trace_rows(path)))
        until = time.monotonic()+0.3
        while time.monotonic() < until:
            clock.publish(message); imu.publish(sample); rig.tick(); time.sleep(0.025)
        ready.publish(Bool(data=False))
        rig.wait(lambda: any(row.get('event') == 'readiness' and row.get('value') is False for row in trace_rows(path)))
        report = DiagnosticArray(); report.header.stamp.sec = 100
        report.status = [DiagnosticStatus(name='dgbot_localization/imu', level=DiagnosticStatus.ERROR,
            message='synthetic_acquisition_not_advancing',
            values=[KeyValue(key='decision_sequence', value='42'), KeyValue(key='accepted_stamp_ns', value='100000000000')])]
        diagnostic.publish(report)
        invalid = Clock(); invalid.clock.sec = -1; clock.publish(invalid)
        rig.wait(lambda: any(row.get('stream') == 'clock' and row.get('event') == 'sample' and row['stamp_ns'] is None for row in trace_rows(path)))
        message.clock.sec = 99; clock.publish(message)
        rig.wait(lambda: any(row.get('clock_epoch') == 1 for row in trace_rows(path)))
        until = time.monotonic()+0.6
        rig.wait(lambda: time.monotonic() >= until)
    result = analyze_timing(path)
    assert result['capture_closed'] and not result['truncated'] and result['physical_release'] is False
    assert result['streams']['clock']['repeats'] >= 1 and result['streams']['clock']['regressions'] == 1
    assert result['streams']['imu']['repeats'] >= 1 and result['max_clock_progress_age_ns'] > 100000000
    loss, = result['readiness_losses']
    assert loss['window_complete'] and loss['nearby_diagnostics'][0]['reason'] == 'synthetic_acquisition_not_advancing'
    (rig.artifacts/'timing-summary.json').write_text(json.dumps(result, indent=2)+'\n')


@pytest.mark.parametrize('limit', ['records', 'bytes'])
def test_trace_capacity_is_explicit_not_a_successful_capture(rig, limit):
    params = recorder_params(rig, **({'max_records': 32} if limit == 'records' else {'max_bytes': 16384}))
    path = Path(params['output_file'])
    publisher = rig.node.create_publisher(DiagnosticArray, params['diagnostics_topic'], 10)
    with rig.process('timing_recorder', params, package='dgbot_localization') as process:
        rig.wait(lambda: publisher.get_subscription_count() > 0)
        report = DiagnosticArray()
        report.status = [DiagnosticStatus(name='dgbot_localization/imu', message='fixture',
            values=[KeyValue(key=f'key{i}', value='x'*256) for i in range(24)])]
        deadline = time.monotonic()+8
        while process.poll() is None and time.monotonic() < deadline:
            publisher.publish(report); time.sleep(0.025)
        assert process.wait(timeout=2) == 3
    result = analyze_timing(path)
    assert result['capture_closed'] and result['truncated'] and result['end_reason'] == 'capacity_limit'
    if limit == 'bytes':
        assert path.stat().st_size <= 16384


@pytest.mark.parametrize('bad', [{'source_mode': 'real'}, {'use_sim_time': True}])
def test_trace_refuses_physical_mode_or_ros_timer_clock(rig, bad):
    params = recorder_params(rig, **bad)
    with rig.process('timing_recorder', params, package='dgbot_localization') as process:
        assert process.wait(timeout=10) == 2
    assert not Path(params['output_file']).exists()


def test_installed_navfn_and_omni_lattice_on_hypothetical_maps(rig):
    primitives = Path(get_package_share_directory('nav2_smac_planner')) / \
        'sample_primitives/5cm_resolution/0.5m_turning_radius/omni/output.json'
    metadata = json.loads(primitives.read_text())['lattice_metadata']
    assert metadata['motion_model'] == 'omni' and metadata['grid_resolution'] == 0.05
    binary = Path(get_package_prefix('dgbot_navigation'))/'lib/dgbot_navigation/planner_probe'
    output = rig.artifacts/'planner-results.json'
    result = subprocess.run([str(binary), str(primitives), str(output)], capture_output=True, text=True, timeout=90)
    (rig.artifacts/'planner.log').write_text(result.stdout+result.stderr)
    assert result.returncode == 0, result.stdout+result.stderr
    report = json.loads(output.read_text()); rows = report['results']
    assert not report['physical_release'] and len(rows) == 6
    for planner in ('NavFn', 'LatticeOmni'):
        open_map = next(row for row in rows if row['scenario'] == 0 and row['planner'] == planner)
        assert open_map['poses'] > 0 and open_map['sampled_footprint_valid']
    wrong_start = next(row for row in rows if row['scenario'] == 2 and row['planner'] == 'LatticeOmni')
    assert wrong_start['poses'] == 0, 'Non-circular colliding start must not be accepted by the Lattice fixture'
    report['primitives_sha256'] = hashlib.sha256(primitives.read_bytes()).hexdigest()
    report['primitives_metadata'] = metadata
    output.write_text(json.dumps(report, indent=2)+'\n')
