"""Finite Sprint 12 acceptance: localhost TCP and isolated DDS only, never a PLC."""
import json
import os
from pathlib import Path
import signal
import socket
import struct
import subprocess
import time

from ament_index_python.packages import get_package_share_directory
from diagnostic_msgs.msg import DiagnosticArray
from geometry_msgs.msg import TwistStamped
import pytest
import rclpy
from rclpy.node import Node
from rclpy.parameter import Parameter
from rclpy.parameter_client import AsyncParameterClient
from std_srvs.srv import Trigger
import yaml


def level(value):
    return int.from_bytes(value, 'little') if isinstance(value, bytes) else int(value)


class Probe(Node):
    def __init__(self):
        super().__init__('industrial_test_probe')
        self.monitor = {}
        self.mock = {}
        self.history = []
        self.create_subscription(DiagnosticArray, '/diagnostics', self.on_monitor, 10)
        self.create_subscription(DiagnosticArray, '/hardware/plc_mock/status', self.on_mock, 10)
        self.health = self.create_client(Trigger, '/hardware/plc/health')
        self.mock_parameters = AsyncParameterClient(self, '/plc_mock_server')
        self.monitor_parameters = AsyncParameterClient(self, '/plc_monitor')

    def on_monitor(self, message):
        self.monitor = {item.name: dict(level=level(item.level), message=item.message,
                                       values={v.key: v.value for v in item.values})
                        for item in message.status if item.name.startswith('dgbot_hardware/')}
        status = {key: value['message'] for key, value in self.monitor.items()}
        if not self.history or self.history[-1] != status:
            self.history.append(status)

    def on_mock(self, message):
        if message.status:
            self.mock = dict(fault=message.status[0].message,
                             values={v.key: v.value for v in message.status[0].values})

    def wait(self, predicate, timeout=12):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            rclpy.spin_once(self, timeout_sec=0.02)
            if predicate():
                return
        raise AssertionError(f'Timeout: monitor={self.monitor}, mock={self.mock}')

    def healthy(self):
        return len(self.monitor) == 5 and all(item['level'] == 0 for item in self.monitor.values())

    def fault(self, mode):
        self.wait(self.mock_parameters.services_are_ready)
        future = self.mock_parameters.set_parameters([Parameter('fault', value=mode)])
        self.wait(future.done)
        assert all(result.successful for result in future.result().results)
        self.wait(lambda: self.mock.get('fault') == mode)

    def health_check(self):
        self.wait(self.health.service_is_ready)
        future = self.health.call_async(Trigger.Request())
        self.wait(future.done, 2)
        return future.result()

    def plc_values(self):
        return self.monitor['dgbot_hardware/plc']['values']


class Rig:
    counter = 0

    def __init__(self, path, monkeypatch):
        self.path = path
        path.mkdir(parents=True, exist_ok=False)
        Rig.counter += 1
        monkeypatch.delenv('ROS_LOCALHOST_ONLY', raising=False)
        # Keep test DDS ports below the Linux ephemeral range (32768–60999).
        monkeypatch.setenv('ROS_DOMAIN_ID', str(30+(os.getpid()+Rig.counter*19) % 55))
        monkeypatch.setenv('ROS_AUTOMATIC_DISCOVERY_RANGE', 'LOCALHOST')
        # Announce more than once inside the launch's bounded discovery window.
        discovery_profile = Path(__file__).with_name('industrial_fastdds.xml').resolve(strict=True)
        monkeypatch.setenv('FASTRTPS_DEFAULT_PROFILES_FILE', str(discovery_profile))
        monkeypatch.setenv('ROS_LOG_DIR', str(path/'ros'))
        self.env = os.environ.copy()
        with socket.socket() as listener:
            listener.bind(('127.0.0.1', 0))
            self.port = listener.getsockname()[1]
        self.share = Path(get_package_share_directory('dgbot_hardware'))
        self.map_file = self.share/'config/industrial_mock_map.yaml'
        self.policy = self.share/'config/industrial_readonly.yaml'
        self.processes, self.logs = [], []
        self.report = dict(result='FAIL', transport='loopback-only', ros_domain_id=self.env['ROS_DOMAIN_ID'])
        rclpy.init(domain_id=int(self.env['ROS_DOMAIN_ID']))
        self.probe = Probe()
        assert self.probe.context.get_domain_id() == int(self.env['ROS_DOMAIN_ID'])

    def start(self, label, command):
        log = (self.path/f'{label}.log').open('w')
        self.logs.append(log)
        process = subprocess.Popen(command, env=self.env, stdout=log, stderr=subprocess.STDOUT,
                                   start_new_session=True)
        self.processes.append(process)
        return process

    def launch(self, **arguments):
        return self.start('launch', ['ros2', 'launch', 'dgbot_bringup', 'commissioning.launch.py',
                                    f'port:={self.port}',
                                    *[f'{key}:={value}' for key, value in arguments.items()]])

    def wait_for_preflight_refusal(self, process, label):
        log = self.path/f'{label}.log'
        started = 'process started with pid'
        self.probe.wait(lambda: process.poll() is not None or started in log.read_text())
        output = log.read_text()
        assert started not in output, 'Preflight allowed child processes to start'
        assert process.returncode not in (None, 0)
        return output

    def monitor(self, map_file=None, include_policy=True, node_name=None, **parameters):
        values = dict(host='127.0.0.1', port=self.port, map_file=str(map_file or self.map_file),
                      transport='mock_tcp')
        values.update(parameters)
        command = ['ros2', 'run', 'dgbot_hardware', 'plc_monitor', '--ros-args']
        if node_name is not None:
            command += ['-r', '__node:='+node_name]
        if include_policy:
            command += ['--params-file', str(self.policy)]
        for key, value in values.items():
            command += ['-p', f'{key}:={value}']
        return self.start('monitor', command)

    def server(self, fault='nominal'):
        return self.start(f'server{len(self.processes)}', ['ros2', 'run', 'dgbot_hardware', 'plc_mock_server',
                          '--ros-args', '-p', f'port:={self.port}', '-p', f'map_file:={self.map_file}',
                          '-p', f'fault:={fault}'])

    @staticmethod
    def stop(process):
        for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGKILL):
            try:
                os.killpg(process.pid, sig)
            except ProcessLookupError:
                return
            try:
                process.wait(timeout=4)
                return
            except subprocess.TimeoutExpired:
                continue

    def close(self):
        for process in reversed(self.processes):
            self.stop(process)
        self.report['diagnostic_history'] = self.probe.history
        self.report['last_mock_status'] = self.probe.mock
        self.report['all_managed_processes_exited'] = all(p.poll() is not None for p in self.processes)
        (self.path/'summary.json').write_text(json.dumps(self.report, indent=2)+'\n')
        self.probe.destroy_node()
        rclpy.try_shutdown()
        for log in self.logs:
            log.close()


@pytest.fixture
def rig(tmp_path, request, monkeypatch):
    base = Path(os.environ.get('DGBOT_VALIDATION_DIR', str(tmp_path)))
    instance = Rig(base/request.node.name, monkeypatch)
    try:
        yield instance
    finally:
        instance.close()


def test_nominal_faults_recovery_and_no_writes(rig):
    launched = rig.launch()
    probe = rig.probe
    probe.wait(probe.healthy, 20)
    assert launched.poll() is None and probe.health_check().success
    for component in ('front_left', 'front_right', 'rear_left', 'rear_right'):
        values = probe.monitor[f'dgbot_hardware/drive/{component}']['values']
        assert float(values[f'{component}_velocity.value']) == -1.25
        assert float(values[f'{component}_encoder.value']) == -123456
    assert float(probe.plc_values()['supply_voltage.value']) == 24.5
    probe.wait(lambda: int(probe.plc_values()['successful_cycles']) >= 100, 20)
    metrics = {}
    for mode in ('disconnect', 'timeout', 'truncated', 'exception', 'wrong_transaction',
                 'wrong_byte_count', 'out_of_range', 'invalid_float', 'freeze_heartbeat',
                 'missing_drive', 'fault_drive', 'drive_not_ready', 'stopped_plc'):
        probe.fault(mode)
        begin = time.monotonic()
        probe.wait(lambda: bool(probe.monitor) and not probe.healthy(), 5)
        elapsed = time.monotonic()-begin
        assert not probe.health_check().success
        metrics[mode] = dict(detected_wall_s=elapsed,
                             messages={k: v['message'] for k, v in probe.monitor.items()})
        if mode == 'freeze_heartbeat':
            assert probe.plc_values()['connected'] == 'true'
            assert any(v['message'] == 'plc_heartbeat_stalled' for v in probe.monitor.values())
        probe.fault('nominal')
        probe.wait(probe.healthy)
        assert probe.health_check().success
        assert all(item['values']['motion_permission'] == 'false' for item in probe.monitor.values())
    counters = probe.mock['values']
    assert int(counters['write_or_unsupported_requests']) == 0
    assert {key for key in counters if key.startswith('fc_')} == {'fc_3', 'fc_4'}
    for topic in ('/cmd_vel/safe', '/cmd_vel/nav', '/joint_states', '/odom/raw', '/tf', '/clock', '/system/ready'):
        assert not probe.get_publishers_info_by_topic(topic), topic
    names = probe.get_node_names()
    assert 'controller_manager' not in names and 'command_safety' not in names
    duplicate = rig.start('duplicate', ['ros2', 'launch', 'dgbot_bringup', 'commissioning.launch.py',
                                      f'port:={rig.port}'])
    probe.wait(lambda: duplicate.poll() is not None)
    assert duplicate.returncode != 0 and launched.poll() is None
    assert 'occupied' in (rig.path/'duplicate.log').read_text()
    probe.wait(probe.monitor_parameters.services_are_ready)
    mutation = probe.monitor_parameters.set_parameters([Parameter('host', value='192.0.2.1')])
    probe.wait(mutation.done)
    assert not mutation.result().results[0].successful
    # Interrupt while a read is awaiting a response. No dangling I/O thread.
    probe.fault('timeout')
    probe.wait(lambda: not probe.healthy())
    begin = time.monotonic()
    rig.stop(launched)
    shutdown_s = time.monotonic()-begin
    assert shutdown_s < 4 and launched.returncode == 0
    rig.report.update(result='PASS', nominal_cycles_at_least=100, failures=metrics,
                      read_only_on_wire=True, duplicate_refused=True,
                      immutable_configuration=True, no_actuation_graph=True,
                      shutdown_during_timeout_wall_s=shutdown_s)


def test_absent_server_restart_and_health_service_responsiveness(rig):
    probe = rig.probe
    monitor = rig.monitor()
    probe.wait(lambda: len(probe.monitor) == 5)
    begin = time.monotonic()
    assert not probe.health_check().success
    health_s = time.monotonic()-begin
    assert health_s < 1.0
    server = rig.server()
    probe.wait(probe.healthy)
    rig.stop(server)
    probe.wait(lambda: not probe.healthy(), 3)
    rig.server()
    probe.wait(probe.healthy)
    assert int(probe.plc_values()['connections']) >= 2 and monitor.poll() is None
    probe.wait(lambda: 'values' in probe.mock)
    assert int(probe.mock['values']['write_or_unsupported_requests']) == 0
    rig.report.update(result='PASS', absent_server_never_healthy=True,
                      recovered_after_server_restart=True, health_response_wall_s=health_s)


def test_frozen_heartbeat_never_healthy_on_startup_or_reconnection(rig):
    probe = rig.probe
    server = rig.server('freeze_heartbeat')
    rig.monitor()
    probe.wait(lambda: len(probe.monitor) == 5 and int(probe.plc_values()['successful_cycles']) >= 10)
    assert not probe.healthy() and not probe.health_check().success
    assert not any('healthy_read_only' in item.values() for item in probe.history)
    probe.fault('nominal')
    probe.wait(probe.healthy)
    rig.stop(server)
    probe.wait(lambda: not probe.healthy())
    cycles = int(probe.plc_values()['successful_cycles'])
    rig.server('freeze_heartbeat')
    probe.wait(lambda: int(probe.plc_values()['successful_cycles']) >= cycles+10)
    assert not probe.healthy() and not probe.health_check().success
    rig.report.update(result='PASS', frozen_initial_value_never_healthy=True,
                      frozen_reconnected_value_never_healthy=True)


@pytest.mark.parametrize('monitor_name', ['plc_monitor', 'renamed_commissioning_monitor'])
def test_robot_profile_refuses_unlocked_commissioning_node(rig, monitor_name):
    monitor = rig.monitor(node_name=monitor_name)
    # Verify the service that identifies the monitor even after a rename.
    rig.probe.wait(lambda: len(rig.probe.monitor) == 5 and rig.probe.health.service_is_ready())
    process = rig.start('robot_profile', ['ros2', 'launch', 'dgbot_bringup', 'base.launch.py', 'backend:=mock'])
    output = rig.wait_for_preflight_refusal(process, 'robot_profile')
    assert monitor.poll() is None
    assert 'graph already occupied' in output
    snapshot = next(line.split('DGBOT preflight: ', 1)[1] for line in output.splitlines()
                    if line.startswith('DGBOT preflight: '))
    snapshot = json.loads(snapshot)
    assert snapshot['state'] == 'occupied'
    assert snapshot['requested_domain'] == snapshot['actual_domain'] == int(rig.env['ROS_DOMAIN_ID'])
    assert monitor_name in snapshot['occupied'] or '/hardware/plc/health' in snapshot['services']
    assert 'controller_manager' not in rig.probe.get_node_names()
    rig.report.update(result='PASS', robot_profile_refuses_unlocked_monitor=True, preflight=snapshot)


@pytest.mark.parametrize('mutation', ['write_function', 'unapproved_map', 'bad_scale',
                                      'missing_drive', 'read_write_access', 'sim_time',
                                      'physical_with_mock_policy', 'physical_implicit_timing'])
def test_invalid_config_never_opens_tcp(rig, mutation):
    node = yaml.safe_load(rig.map_file.read_text())
    parameters = {}
    if mutation == 'write_function':
        node['fields'][0]['function'] = 23
    elif mutation == 'unapproved_map':
        node['kind'] = 'physical'
    elif mutation == 'bad_scale':
        node['fields'][0]['scale'] = float('nan')
    elif mutation == 'missing_drive':
        node['fields'][2]['role'] = 'telemetry'
    elif mutation == 'read_write_access':
        node['fields'][0]['access'] = 'read_write'
    elif mutation == 'sim_time':
        parameters['use_sim_time'] = 'true'
    elif mutation.startswith('physical_'):
        # Negative schema fixture only; never a commissioned physical map.
        node.update(kind='physical', map_id='negative-schema-test-only')
        node['evidence']['approved'] = True
        parameters.update(transport='physical_tcp', allow_physical_reads='true', unit_id=1)
        if mutation == 'physical_implicit_timing':
            parameters.update(include_policy=False, policy_kind='physical')
    filename = rig.path/'invalid.yaml'
    filename.write_text(yaml.safe_dump(node))
    with socket.socket() as listener:
        listener.bind(('127.0.0.1', rig.port))
        listener.listen()
        listener.settimeout(0.1)
        process = rig.monitor(filename, **parameters)
        rig.probe.wait(lambda: process.poll() is not None)
        assert process.returncode != 0
        with pytest.raises(socket.timeout):
            listener.accept()
    rig.report.update(result='PASS', rejected=mutation, tcp_connections=0)


def test_physical_launch_has_no_default_map(rig):
    process = rig.launch(transport='physical_tcp', start_mock='false', allow_physical_reads='true', host='127.0.0.1')
    rig.probe.wait(lambda: process.poll() is not None)
    assert process.returncode != 0
    assert 'physical maps have no default' in (rig.path/'launch.log').read_text()
    assert not {'plc_monitor', 'plc_mock_server'}.intersection(rig.probe.get_node_names())
    rig.report.update(result='PASS', physical_map_not_invented=True)


def test_mock_port_conflict_never_contacts_unrelated_listener(rig):
    with socket.socket() as listener:
        listener.bind(('127.0.0.1', rig.port))
        listener.listen()
        listener.settimeout(0.1)
        process = rig.launch()
        rig.probe.wait(lambda: process.poll() is not None)
        assert process.returncode != 0
        with pytest.raises(socket.timeout):
            listener.accept()
    assert 'plc_monitor' not in rig.probe.get_node_names()
    rig.report.update(result='PASS', occupied_port_never_queried=True, tcp_connections=0)


def test_commissioning_refuses_actuator_authority(rig):
    publisher = rig.probe.create_publisher(TwistStamped, '/cmd_vel/safe', 10)
    # Seeing one's own publisher in a local graph cache does not establish
    # that another DDS participant can discover the test fixture yet.
    context = rclpy.context.Context()
    rclpy.init(context=context, domain_id=int(rig.env['ROS_DOMAIN_ID']))
    witness = rclpy.create_node('industrial_fixture_witness', context=context)
    witness.create_subscription(TwistStamped, '/cmd_vel/safe', lambda msg: None, 10)
    try:
        deadline = time.monotonic()+10

        def visible():
            return publisher.get_subscription_count() > 0 and \
                len(witness.get_publishers_info_by_topic('/cmd_vel/safe')) == 1

        while time.monotonic() < deadline and not visible():
            rclpy.spin_once(witness, timeout_sec=.02)
            rclpy.spin_once(rig.probe, timeout_sec=.02)
        assert visible(), 'Fixture was not advertised to another participant graph'
        process = rig.launch()
        output = rig.wait_for_preflight_refusal(process, 'launch')
        assert 'isolated domain' in output
        assert not {'plc_monitor', 'plc_mock_server'}.intersection(rig.probe.get_node_names())
    finally:
        witness.destroy_node()
        rclpy.shutdown(context=context)
        rig.probe.destroy_publisher(publisher)
    rig.report.update(result='PASS', actuator_graph_refused_before_startup=True)


def test_mock_rejects_write_and_combined_read_write_requests(rig):
    rig.server()
    rig.probe.wait(lambda: bool(rig.probe.mock))
    def exact(connection, length):
        result = b''
        while len(result) < length:
            chunk = connection.recv(length-len(result))
            assert chunk
            result += chunk
        return result
    with socket.create_connection(('127.0.0.1', rig.port), timeout=1) as connection:
        for function in (6, 16, 23):
            request = struct.pack('>HHHBBHH', function, 0, 6, 1, function, 0, 1)
            connection.sendall(request)
            header = exact(connection, 7)
            length = struct.unpack('>H', header[4:6])[0]
            assert exact(connection, length-1) == bytes([function | 0x80, 1])
        # A fragmented TCP read request still gets the correct register value.
        request = struct.pack('>HHHBBHH', 99, 0, 6, 1, 3, 1, 1)
        connection.sendall(request[:3])
        time.sleep(0.01)
        connection.sendall(request[3:])
        header = exact(connection, 7)
        assert exact(connection, struct.unpack('>H', header[4:6])[0]-1) == bytes([3, 2, 0, 1])
    rig.probe.wait(lambda: int(rig.probe.mock['values']['write_or_unsupported_requests']) == 3)
    rig.report.update(result='PASS', intentional_write_probes_rejected=[6, 16, 23],
                      fragmented_tcp_read_passed=True, physical_io=False)
