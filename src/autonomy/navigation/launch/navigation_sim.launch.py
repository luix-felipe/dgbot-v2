"""One simulation, EKF odom authority, AMCL map authority and holonomic Nav2."""
from launch import LaunchDescription
import math
from pathlib import Path
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription, OpaqueFunction
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue
from launch_ros.substitutions import FindPackageShare


def _check_inputs(context):
    """ROS Node otherwise only warns on missing YAML and starts with defaults."""
    files = [LaunchConfiguration(name).perform(context)
             for name in ('params_file', 'mission_file', 'map')]
    files.append(str(Path(FindPackageShare('dgbot_localization').perform(context)) /
                     'config/slam_scan_filter.yaml'))
    for filename in files:
        if not Path(filename).is_file():
            raise RuntimeError(f'Required navigation resource missing: {filename}; rebuild the workspace')
    payload = float(LaunchConfiguration('payload_mass').perform(context))
    if not math.isfinite(payload) or not 0 <= payload <= 20:
        raise RuntimeError('This simulation profile supports only centered payload_mass from 0 to 20 kg')
    return []


def generate_launch_description():
    share = FindPackageShare('dgbot_navigation')
    local = FindPackageShare('dgbot_localization')
    params = LaunchConfiguration('params_file')
    rviz = PathJoinSubstitution([share, 'rviz', 'navigation.rviz'])
    tree = PathJoinSubstitution([share, 'behavior_trees', 'navigate.xml'])
    defaults = {'gui': 'true', 'headless': 'false', 'launch_rviz': 'true',
                'payload_mass': '0.0', 'run_mission': 'false', 'safety_enabled_on_start': 'true',
                'x': '4.0', 'y': '2.0', 'yaw': '3.14159265359',
                'initial_pose_x': '0.0', 'initial_pose_y': '0.0', 'initial_pose_yaw': '0.0'}
    arguments = [DeclareLaunchArgument(key, default_value=value) for key, value in defaults.items()]
    arguments += [
        DeclareLaunchArgument('params_file', default_value=PathJoinSubstitution([share, 'config', 'nav2_sim.yaml'])),
        DeclareLaunchArgument('mission_file', default_value=PathJoinSubstitution([share, 'config', 'mission.yaml'])),
        DeclareLaunchArgument('map', default_value=PathJoinSubstitution([share, 'maps', 'factory_floor', 'sim-v001', 'map.yaml'])),
        DeclareLaunchArgument('scan_topic', default_value='/scan/slam',
                              description='Explicit scan input; override only in isolated fault tests.'),
    ]
    robot = IncludeLaunchDescription(PythonLaunchDescriptionSource(PathJoinSubstitution([
        local, 'launch', 'localization_sim.launch.py'])), launch_arguments={
            **{key: LaunchConfiguration(key) for key in ('gui', 'headless', 'launch_rviz', 'payload_mass', 'x', 'y', 'yaw')},
            'rviz_config': rviz, 'launch_ekf': 'true',
            'allow_test_source': 'false',
            'safety_enabled_on_start': LaunchConfiguration('safety_enabled_on_start'),
        }.items())
    filter_node = Node(package='laser_filters', executable='scan_to_scan_filter_chain',
                       parameters=[PathJoinSubstitution([local, 'config', 'slam_scan_filter.yaml'])],
                       remappings=[('scan', '/scan'), ('scan_filtered', '/scan/slam')], output='screen')
    nodes = [robot, filter_node]
    # Instantiate only the official servers required here. Avoid unrelated route/docking defaults.
    servers = [('nav2_map_server', 'map_server'), ('nav2_amcl', 'amcl'),
               ('nav2_controller', 'controller_server'), ('nav2_planner', 'planner_server'),
               ('nav2_behaviors', 'behavior_server'), ('nav2_bt_navigator', 'bt_navigator'),
               ('nav2_waypoint_follower', 'waypoint_follower'),
               ('nav2_velocity_smoother', 'velocity_smoother'),
               ('nav2_collision_monitor', 'collision_monitor')]
    for package, executable in servers:
        extra = {'use_sim_time': True}
        if executable == 'map_server':
            extra['yaml_filename'] = LaunchConfiguration('map')
        if executable == 'amcl':
            for axis in ('x', 'y', 'yaw'):
                extra['initial_pose.' + axis] = ParameterValue(LaunchConfiguration('initial_pose_' + axis), value_type=float)
        if executable == 'bt_navigator':
            extra['default_nav_to_pose_bt_xml'] = tree
        remaps = [('/scan/slam', LaunchConfiguration('scan_topic'))]
        if executable in ('controller_server', 'behavior_server'):
            remaps += [('cmd_vel', '/cmd_vel/nav_raw')]
        if executable == 'velocity_smoother':
            remaps += [('cmd_vel', '/cmd_vel/nav_raw'), ('cmd_vel_smoothed', '/cmd_vel/nav_smoothed')]
        nodes.append(Node(package=package, executable=executable, name=executable,
                          parameters=[params, extra], remappings=remaps, output='screen'))
    nodes += [
        Node(package='nav2_lifecycle_manager', executable='lifecycle_manager',
             name='lifecycle_manager_navigation', output='screen', parameters=[{
                 'use_sim_time': True, 'autostart': True,
                 'node_names': [name for _, name in servers], 'bond_timeout': 4.0}]),
        Node(package='dgbot_navigation', executable='sim_command_gate', output='screen', parameters=[{
            'backend': 'sim', 'use_sim_time': True, 'scan_topic': LaunchConfiguration('scan_topic')}]),
        Node(package='dgbot_navigation', executable='mission_runner', output='screen',
             parameters=[LaunchConfiguration('mission_file'), {'use_sim_time': True}],
             condition=IfCondition(LaunchConfiguration('run_mission'))),
    ]
    return LaunchDescription(arguments + [OpaqueFunction(function=_check_inputs)] + nodes)
