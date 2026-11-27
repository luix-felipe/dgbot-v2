"""Isolated read-only commissioning; no controllers, arming or simulated clock.

Physical reads require explicit authorization and reviewed map/policy files.
This is not the Sprint 13 traction fixture and cannot issue drive commands.
"""

import fcntl
import math
import os
from pathlib import Path
import socket
import tempfile
import time

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, OpaqueFunction, RegisterEventHandler, TimerAction
from launch.event_handlers import OnProcessExit, OnProcessIO
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
import yaml

_locks = []


def _resolve(values, share):
    mode = values['transport']
    if mode not in ('mock_tcp', 'physical_tcp'):
        raise RuntimeError('Explicit transport mock_tcp/physical_tcp required; no fallback')
    for key in ('start_mock', 'allow_physical_reads'):
        if values[key] not in ('true', 'false'):
            raise RuntimeError(f'{key} must be true or false')
    start_mock = values['start_mock'] == 'true'
    authorized = values['allow_physical_reads'] == 'true'
    map_file = values['map_file'] or (str(share/'config/industrial_mock_map.yaml') if mode == 'mock_tcp' else '')
    if not map_file or not Path(map_file).is_file():
        raise RuntimeError('An existing register map is required; physical maps have no default')
    register_map = yaml.safe_load(Path(map_file).read_text())
    if not isinstance(register_map, dict):
        raise RuntimeError('Register map must be a mapping')
    host = values['host'] or ('127.0.0.1' if mode == 'mock_tcp' else '')
    port = int(values['port'] or ('15020' if mode == 'mock_tcp' else '0'))
    unit = int(values['unit_id'] or ('1' if mode == 'mock_tcp' else '-1'))
    if not 1 <= port <= 65535 or not 0 <= unit <= 255:
        raise RuntimeError('Explicit valid TCP port and unit_id required')
    if mode == 'mock_tcp':
        if host != '127.0.0.1' or port < 1024 or register_map.get('kind') != 'synthetic' or authorized:
            raise RuntimeError('Mock requires loopback, synthetic map and no physical authorization')
    else:
        evidence = register_map.get('evidence', {})
        if start_mock or not host or not values['config_file'] or not authorized or register_map.get('kind') != 'physical' or \
                not isinstance(evidence, dict) or evidence.get('approved') is not True:
            raise RuntimeError('Physical reads require explicit target, approved physical map, authorization and start_mock=false')
    config_file = values['config_file'] or str(share/'config/industrial_readonly.yaml')
    document = yaml.safe_load(Path(config_file).read_text())
    if not isinstance(document, dict) or set(document) != {'plc_monitor'} or \
            set(document['plc_monitor']) != {'ros__parameters'}:
        raise RuntimeError('Invalid communication policy structure')
    policy = document['plc_monitor']['ros__parameters']
    numeric = {'response_timeout', 'poll_hz', 'stale_timeout', 'heartbeat_timeout',
               'reconnect_initial', 'reconnect_max'}
    if not isinstance(policy, dict) or set(policy) != numeric | {'use_sim_time', 'policy_kind'} or \
            policy['use_sim_time'] is not False or policy['policy_kind'] != register_map.get('kind'):
        raise RuntimeError('Read-only commissioning requires explicit wall-clock policy')
    for key in numeric:
        value = policy[key]
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
            raise RuntimeError(f'Invalid communication policy: {key}')
        policy[key] = float(value)
    return dict(**policy, transport=mode, host=host, port=port, unit_id=unit,
                allow_physical_reads=authorized, map_file=map_file), start_mock


def _preflight(start_mock):
    # Share the per-user/domain lock with integrated robot profiles.
    domain = os.environ.get('ROS_DOMAIN_ID', '0')
    if not domain.isdigit():
        raise RuntimeError('ROS_DOMAIN_ID must be numeric')
    descriptor = (Path(tempfile.gettempdir())/f'dgbot_bringup_{os.getuid()}_{int(domain)}.lock').open('a')
    try:
        fcntl.flock(descriptor.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError as error:
        descriptor.close()
        raise RuntimeError('Commissioning domain already occupied') from error
    _locks.append(descriptor)
    # Some RMWs can leave an empty-looking graph when socket creation fails.
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.bind(('127.0.0.1', 0))
    except OSError as error:
        raise RuntimeError('Local DDS sockets unavailable; isolation cannot be verified') from error
    import rclpy
    from geometry_msgs.msg import TwistStamped
    from rclpy.executors import SingleThreadedExecutor
    from rclpy.qos import qos_profile_sensor_data
    context = rclpy.context.Context()
    rclpy.init(args=[], context=context, domain_id=int(domain))
    node = rclpy.create_node('_industrial_preflight', context=context, use_global_arguments=False)
    executor = SingleThreadedExecutor(context=context)
    executor.add_node(node)
    try:
        if context.get_domain_id() != int(domain):
            raise RuntimeError('Preflight DDS domain differs from the requested commissioning domain')
        # Observe DDS endpoint matching independently of the ROS graph cache.
        # Best effort matches both reliable and best-effort publishers.
        command = node.create_subscription(TwistStamped, '/cmd_vel/safe',
                                           lambda _: None, qos_profile_sensor_data)
        forbidden = {'plc_monitor', 'system_supervisor', 'controller_manager', 'command_safety',
                     'robot_state_publisher', 'ekf_filter_node', 'amcl', 'slam_toolbox',
                     'sensors_health_monitor', 'offline_navigation_guard', 'offline_mission_runner'}
        if start_mock:
            forbidden.add('plc_mock_server')
        deadline = time.monotonic() + 3.0
        while True:
            names = node.get_node_names()
            if command.get_publisher_count() or forbidden.intersection(names) or any(
                    node.get_publishers_info_by_topic(topic) for topic in ('/clock', '/cmd_vel/safe')):
                raise RuntimeError('Commissioning requires an isolated domain without actuator/simulation authorities')
            if time.monotonic() >= deadline:
                if node.get_name() not in names:
                    raise RuntimeError('DDS discovery unverified: preflight node missing from its own graph')
                return
            executor.spin_once(timeout_sec=0.05)
    finally:
        executor.shutdown()
        node.destroy_node()
        rclpy.shutdown(context=context)


def _required_exited(event, context):
    if not context.is_shutdown:
        raise RuntimeError(f'Required commissioning process exited: {event.process_name}, code={event.returncode}')
    return []


def _compose(context):
    share = Path(get_package_share_directory('dgbot_hardware'))
    keys = ('transport', 'map_file', 'config_file', 'host', 'port', 'unit_id', 'allow_physical_reads', 'start_mock')
    settings, start_mock = _resolve({key: LaunchConfiguration(key).perform(context) for key in keys}, share)
    _preflight(start_mock)
    monitor = Node(package='dgbot_hardware', executable='plc_monitor', name='plc_monitor',
                   output='screen', parameters=[settings])
    actions = [RegisterEventHandler(OnProcessExit(target_action=monitor, on_exit=_required_exited)), monitor]
    if start_mock:
        server = Node(package='dgbot_hardware', executable='plc_mock_server', name='plc_mock_server',
                      output='screen', parameters=[{key: settings[key] for key in ('map_file', 'port', 'unit_id', 'use_sim_time')}])
        # Start the client only after our own server has bound its port. A port
        # conflict must not let a synthetic map query an unrelated listener.
        output = bytearray()
        started = False

        def server_ready(event):
            nonlocal started
            if started:
                return []
            output.extend(event.text)
            if not started and b'PLC_MOCK_READY\n' in output:
                started = True
                return actions
            return []

        def startup_deadline(context):
            if not started and not context.is_shutdown:
                raise RuntimeError('Synthetic server did not confirm its listening socket')
            return []

        return [RegisterEventHandler(OnProcessExit(target_action=server, on_exit=_required_exited)),
                RegisterEventHandler(OnProcessIO(target_action=server, on_stdout=server_ready)), server,
                TimerAction(period=10.0, actions=[OpaqueFunction(function=startup_deadline)])]
    return actions


def generate_launch_description():
    defaults = {'transport': 'mock_tcp', 'map_file': '', 'config_file': '', 'host': '',
                'port': '', 'unit_id': '', 'allow_physical_reads': 'false', 'start_mock': 'true'}
    return LaunchDescription([*[DeclareLaunchArgument(key, default_value=value)
                                for key, value in defaults.items()], OpaqueFunction(function=_compose)])
