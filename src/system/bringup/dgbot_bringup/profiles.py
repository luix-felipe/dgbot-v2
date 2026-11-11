"""Validate and compose the supported mock/sim profiles before starting nodes.

Industrial commissioning has a separate entry point. The Sprint 13 synthetic
plugin does not enable real/hybrid; the Sprint 14 sensor bench is still planned.
"""

from pathlib import Path
from contextlib import ExitStack
import fcntl
import math
import os
import json
import socket
import tempfile
import time

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import (DeclareLaunchArgument, IncludeLaunchDescription, LogInfo,
                            OpaqueFunction, RegisterEventHandler, Shutdown)
from launch.event_handlers import OnProcessExit
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
import yaml


# Explicit allowlist: plugin availability alone never approves a physical profile.
TARGETS = {
    ('description', 'mock'): ('dgbot_description', 'view_model.launch.py'),
    ('base', 'mock'): ('dgbot_hardware', 'mock_control.launch.py'),
    ('base', 'sim'): ('dgbot_hardware', 'sim_control.launch.py'),
    ('sim', 'sim'): ('dgbot_sensors', 'factory_sim.launch.py'),
    ('localization', 'sim'): ('dgbot_localization', 'localization_sim.launch.py'),
    ('slam', 'sim'): ('dgbot_localization', 'mapping_sim.launch.py'),
    ('navigation', 'sim'): ('dgbot_navigation', 'navigation_sim.launch.py'),
}

# The CLI parent owns these descriptors until exit. They are close-on-exec,
# so robot children cannot retain a stale lock after their launch parent exits.
_profile_locks = []


def lock_profile():
    domain = os.environ.get('ROS_DOMAIN_ID', '0')
    if not domain.isdigit():
        raise RuntimeError('ROS_DOMAIN_ID must be numeric')
    path = Path(tempfile.gettempdir()) / f'dgbot_bringup_{os.getuid()}_{int(domain)}.lock'
    descriptor = path.open('a')
    try:
        fcntl.flock(descriptor.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError as error:
        descriptor.close()
        raise RuntimeError(f'Robot graph already occupied: local bringup lock for domain {domain}') from error
    _profile_locks.append(descriptor)


def load_policy(filename, backend):
    path = Path(filename)
    if not path.is_file():
        raise RuntimeError(f'Bringup profile missing: {path}')
    policy = yaml.safe_load(path.read_text())
    expected = {'backend', 'use_sim_time', 'startup_timeout', 'input_timeout',
                'shutdown_timeout', 'stop_dwell'}
    if not isinstance(policy, dict) or set(policy) != expected:
        raise RuntimeError('Bringup profile has missing or unknown keys')
    if policy['backend'] != backend or policy['use_sim_time'] is not (backend == 'sim'):
        raise RuntimeError('Backend/clock mismatch in bringup profile')
    for key in expected - {'backend', 'use_sim_time'}:
        value = policy[key]
        if isinstance(value, bool) or not isinstance(value, (int, float)) or \
                not math.isfinite(value) or value <= 0:
            raise RuntimeError(f'Invalid bringup parameter: {key}')
        # rclcpp declares these parameters as doubles, including when an
        # operator writes a whole number (e.g. startup_timeout: 30) in YAML.
        policy[key] = float(value)
    return policy


def validate_selection(mode, backend):
    if (mode, backend) not in TARGETS:
        raise RuntimeError(
            f'Unsupported bringup mode={mode}, backend={backend}. '
            'real/hybrid require implemented and validated drivers; no fallback is allowed.')


def preflight_packages(mode, backend):
    packages = {'dgbot_bringup', 'dgbot_description', 'robot_state_publisher', 'xacro'}
    if mode == 'description':
        packages.add('joint_state_publisher')
    else:
        packages |= {'dgbot_hardware', 'dgbot_safety', 'controller_manager',
                     'joint_state_broadcaster', 'mecanum_drive_controller'}
    if backend == 'sim':
        packages |= {'ros_gz_sim', 'ros_gz_bridge', 'gz_ros2_control'}
    if mode in ('sim', 'localization', 'slam', 'navigation'):
        packages.add('dgbot_sensors')
    if mode in ('localization', 'slam', 'navigation'):
        packages |= {'dgbot_localization', 'robot_localization'}
    if mode in ('slam', 'navigation'):
        packages.add('laser_filters')
    if mode == 'slam':
        packages.add('slam_toolbox')
    if mode == 'navigation':
        packages |= {'dgbot_navigation', 'nav2_amcl', 'nav2_map_server', 'nav2_controller',
                     'nav2_planner', 'nav2_behaviors', 'nav2_bt_navigator',
                     'nav2_waypoint_follower', 'nav2_velocity_smoother',
                     'nav2_collision_monitor', 'nav2_lifecycle_manager'}
    for package in sorted(packages):
        get_package_share_directory(package)
    resources = [('dgbot_description', 'urdf/dgbot.urdf.xacro')]
    if mode != 'description':
        resources += [('dgbot_hardware', 'config/controllers.yaml'),
                      ('dgbot_hardware', f'urdf/dgbot_{backend}.urdf.xacro'),
                      ('dgbot_safety', 'config/safety.yaml')]
    if mode == 'base' and backend == 'sim':
        resources.append(('dgbot_description', 'worlds/minimal_world.sdf'))
    if mode in ('sim', 'localization', 'slam', 'navigation'):
        resources += [('dgbot_description', 'worlds/factory_floor.sdf'),
                      ('dgbot_sensors', 'config/sim_bridge.yaml')]
    if mode in ('localization', 'slam', 'navigation'):
        resources += [('dgbot_localization', 'config/ekf.yaml'),
                      ('dgbot_localization', 'config/health.yaml')]
    if mode in ('slam', 'navigation'):
        resources.append(('dgbot_localization', 'config/slam_scan_filter.yaml'))
    if mode == 'slam':
        resources.append(('dgbot_localization', 'config/slam_mapping.yaml'))
    if mode == 'navigation':
        resources += [('dgbot_navigation', 'config/nav2_sim.yaml'),
                      ('dgbot_navigation', 'config/mission.yaml'),
                      ('dgbot_navigation', 'behavior_trees/navigate.xml'),
                      ('dgbot_navigation', 'maps/factory_floor/sim-v001/map.yaml'),
                      ('dgbot_navigation', 'maps/factory_floor/sim-v001/map.pgm')]
    for package, relative in resources:
        path = Path(get_package_share_directory(package))/relative
        if not path.is_file():
            raise RuntimeError(f'Required bringup resource missing: {path}')
    return sorted(packages)


CRITICAL_NODES = {
    'system_supervisor', 'command_safety', 'controller_manager',
    'robot_state_publisher', 'ekf_filter_node', 'amcl', 'slam_toolbox',
    'plc_monitor', 'plc_mock_server', 'sensors_health_monitor',
    'offline_navigation_guard', 'offline_mission_runner',
}
CRITICAL_TOPICS = {
    '/cmd_vel/safe', '/robot_description', '/clock',
    '/sensors/offline/status', '/sensors/replay/status',
}


def graph_snapshot(node, commissioning_available=False):
    """Independent graph views: a node name is not the only authority signal."""
    names = set(node.get_node_names())
    topics = {topic for topic in CRITICAL_TOPICS if node.get_publishers_info_by_topic(topic)}
    # Commissioning may rename its node. Its standard read-only service still
    # identifies an incompatible profile; generic diagnostics remain allowed.
    # A global service-name list can include client-only endpoints in Jazzy.
    # Use actual server availability, supplied by a non-invoking client probe.
    services = {'/hardware/plc/health'} if commissioning_available else set()
    diagnostic_nodes = {endpoint.node_name for endpoint in
                        node.get_publishers_info_by_topic('/diagnostics')}
    return names, topics, services, CRITICAL_NODES.intersection(names | diagnostic_nodes)


def check_graph():
    """Use a three-second discovery window; incompatible observations refuse.

    This is cooperative discovery, not proof against hidden or hostile peers.
    Never treat failed discovery as an empty graph or retry into acceptance.
    """
    # Socket failure must not look like an isolated, empty DDS graph.
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.bind(('127.0.0.1', 0))
    except OSError as error:
        raise RuntimeError('Local DDS sockets unavailable; graph isolation cannot be verified') from error
    import rclpy
    from rclpy.executors import SingleThreadedExecutor
    from std_srvs.srv import Trigger
    expected_domain = int(os.environ.get('ROS_DOMAIN_ID', '0'))
    with ExitStack() as cleanup:
        context = rclpy.context.Context()
        rclpy.init(args=[], context=context, domain_id=expected_domain)
        cleanup.callback(rclpy.shutdown, context=context)
        actual_domain = context.get_domain_id()
        if actual_domain != expected_domain:
            raise RuntimeError('Preflight DDS domain differs from the requested profile domain')
        node = rclpy.create_node('_dgbot_bringup_preflight', context=context,
                                 use_global_arguments=False)
        cleanup.callback(node.destroy_node)
        commissioning = node.create_client(Trigger, '/hardware/plc/health')
        executor = SingleThreadedExecutor(context=context)
        cleanup.callback(executor.shutdown)
        executor.add_node(node)
        deadline = time.monotonic() + 3.0
        observed = set()
        while True:
            names, topics, services, occupied = graph_snapshot(node, commissioning.service_is_ready())
            observed.update(names)
            blocked = bool(occupied or topics or services)
            finished = time.monotonic() >= deadline
            if blocked or finished:
                state = 'occupied' if blocked else (
                    'clear' if node.get_name() in names else 'unverified')
                print('DGBOT preflight: '+json.dumps(dict(
                    state=state, requested_domain=expected_domain, actual_domain=actual_domain,
                    nodes=sorted(observed), occupied=sorted(occupied),
                    topics=sorted(topics), services=sorted(services))), flush=True)
                if blocked:
                    raise RuntimeError(f'Robot graph already occupied: nodes={sorted(occupied)}, '
                                       f'topics={sorted(topics)}, services={sorted(services)}')
                if state != 'clear':
                    raise RuntimeError('DDS discovery unverified: preflight node missing from its own graph')
                return
            # Refuse on first observation, not just the final cache snapshot.
            executor.spin_once(timeout_sec=0.05)


def _supervisor_exited(event, context):
    if context.is_shutdown:
        return []
    if event.returncode != 0:
        raise RuntimeError(f'Bringup supervisor failed with code {event.returncode}')
    return [Shutdown(reason='Coordinated DGBOT shutdown completed')]


def _compose(context, mode):
    backend = LaunchConfiguration('backend').perform(context)
    validate_selection(mode, backend)
    share = Path(get_package_share_directory('dgbot_bringup'))
    config = LaunchConfiguration('profile_file').perform(context) or str(share/'config'/f'{backend}.yaml')
    policy = load_policy(config, backend)
    payload = float(LaunchConfiguration('payload_mass').perform(context))
    if not math.isfinite(payload) or not 0 <= payload <= 20:
        raise RuntimeError('payload_mass must be finite and within the validated 0..20 kg envelope')
    for key in ('gui', 'headless', 'launch_rviz', 'allow_test_source', 'run_mission', 'auto_arm'):
        if LaunchConfiguration(key).perform(context) not in ('true', 'false'):
            raise RuntimeError(f'{key} must be true or false')
    if mode != 'navigation' and LaunchConfiguration('run_mission').perform(context) == 'true':
        raise RuntimeError('run_mission is available only in navigation mode')
    if mode == 'navigation' and LaunchConfiguration('allow_test_source').perform(context) == 'true':
        raise RuntimeError('The navigation profile refuses the test command source')
    preflight_packages(mode, backend)
    package, launch_file = TARGETS[(mode, backend)]
    target = Path(get_package_share_directory(package))/'launch'/launch_file
    if not target.is_file():
        raise RuntimeError(f'Required launch missing: {target}')
    forwarding = {}
    if mode == 'description':
        forwarding = {'launch_rviz': LaunchConfiguration('launch_rviz'),
                      'use_sim_time': 'false', 'use_joint_state_publisher_gui': 'false'}
    else:
        forwarding['payload_mass'] = LaunchConfiguration('payload_mass')
        if backend == 'sim':
            forwarding.update({key: LaunchConfiguration(key) for key in ('gui', 'headless')})
        if mode in ('sim', 'localization', 'slam', 'navigation'):
            forwarding['launch_rviz'] = LaunchConfiguration('launch_rviz')
        if mode in ('localization', 'slam', 'navigation'):
            forwarding.update(safety_enabled_on_start='false',
                              allow_test_source=LaunchConfiguration('allow_test_source'))
        if mode in ('slam', 'navigation'):
            forwarding['y'] = '2.0'
        if mode == 'navigation':
            forwarding['run_mission'] = LaunchConfiguration('run_mission')
            forwarding['scan_topic'] = LaunchConfiguration('scan_topic')
            navigation_share = Path(get_package_share_directory('dgbot_navigation'))
            navigation_defaults = {
                'map': navigation_share/'maps/factory_floor/sim-v001/map.yaml',
                'params_file': navigation_share/'config/nav2_sim.yaml',
                'mission_file': navigation_share/'config/mission.yaml',
            }
            for key in ('map', 'params_file', 'mission_file'):
                value = LaunchConfiguration(key).perform(context) or str(navigation_defaults[key])
                if not Path(value).is_file():
                    raise RuntimeError(f'Required navigation resource missing: {value}')
                forwarding[key] = value
    lock_profile()
    check_graph()
    supervisor = Node(
        package='dgbot_bringup', executable='system_supervisor', name='system_supervisor',
        output='screen', parameters=[{
            **{key: value for key, value in policy.items() if key != 'backend'},
            'mode': mode, 'backend': backend,
            'auto_arm': LaunchConfiguration('auto_arm').perform(context) == 'true',
        }])
    actions = [LogInfo(msg=f'DGBOT bringup: mode={mode}, backend={backend}, profile={config}'),
               RegisterEventHandler(OnProcessExit(target_action=supervisor,
                                                  on_exit=_supervisor_exited)), supervisor]
    if mode in ('base', 'sim'):
        actions.append(IncludeLaunchDescription(PythonLaunchDescriptionSource(str(
            Path(get_package_share_directory('dgbot_safety'))/'launch/safety.launch.py')),
            launch_arguments={'use_sim_time': str(backend == 'sim').lower(),
                              'enabled_on_start': 'false',
                              'allow_test_source': LaunchConfiguration('allow_test_source'),
                              'require_estop_heartbeat': 'false'}.items()))
    actions.append(IncludeLaunchDescription(PythonLaunchDescriptionSource(str(target)),
                                            launch_arguments=forwarding.items()))
    return actions


def make_launch(mode, default_backend):
    defaults = {'backend': default_backend, 'profile_file': '', 'gui': 'true',
                'headless': 'false', 'launch_rviz': 'true', 'payload_mass': '0.0',
                'auto_arm': 'true', 'allow_test_source': 'false', 'run_mission': 'false',
                'map': '', 'params_file': '', 'mission_file': '', 'scan_topic': '/scan/slam'}
    descriptions = {
        'backend': 'Explicit backend; mock/sim only where implemented. real/hybrid are rejected.',
        'profile_file': 'Backend supervisory YAML; empty selects config/<backend>.yaml.',
        'auto_arm': 'Enable safety only after readiness checks pass.',
        'allow_test_source': 'Enable /cmd_vel/test only in isolated validation, never navigation.',
        'run_mission': 'Opt-in autonomous A-B-A motion, navigation simulation only.',
    }
    return LaunchDescription([
        *[DeclareLaunchArgument(key, default_value=value,
                               description=descriptions.get(key, key)) for key, value in defaults.items()],
        OpaqueFunction(function=_compose, args=[mode]),
    ])
