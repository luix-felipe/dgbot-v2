"""Compose Sprint 7 state estimation with one asynchronous SLAM mapper."""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.substitutions import FindPackageShare
from launch_ros.actions import Node


def generate_launch_description():
    """Keep EKF odom TF ownership; SLAM owns only map -> odom."""
    share = FindPackageShare('dgbot_localization')
    forwarded = (
        'payload_mass', 'gui', 'headless', 'paused', 'launch_rviz',
        'allow_test_source', 'safety_enabled_on_start', 'x', 'y', 'z', 'roll', 'pitch', 'yaw',
    )
    defaults = {
        'payload_mass': '0.0', 'gui': 'true', 'headless': 'false',
        'paused': 'false', 'launch_rviz': 'true', 'x': '4.0', 'y': '0.0',
        'allow_test_source': 'false', 'safety_enabled_on_start': 'true', 'z': '0.001', 'roll': '0.0',
        'pitch': '0.0', 'yaw': '3.14159265359',
    }
    arguments = [DeclareLaunchArgument(name, default_value=defaults[name])
                 for name in forwarded]
    arguments += [
        DeclareLaunchArgument('slam_params_file', default_value=PathJoinSubstitution([
            share, 'config', 'slam_mapping.yaml',
        ])),
        DeclareLaunchArgument('rviz_config', default_value=PathJoinSubstitution([
            share, 'rviz', 'mapping.rviz',
        ])),
        DeclareLaunchArgument('scan_filter_params_file', default_value=PathJoinSubstitution([
            share, 'config', 'slam_scan_filter.yaml',
        ])),
    ]
    local_state = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(PathJoinSubstitution([
            share, 'launch', 'localization_sim.launch.py',
        ])),
        launch_arguments={
            **{name: LaunchConfiguration(name) for name in forwarded},
            'rviz_config': LaunchConfiguration('rviz_config'),
            'launch_ekf': 'true',
        }.items(),
    )
    mapper = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(PathJoinSubstitution([
            FindPackageShare('slam_toolbox'), 'launch', 'online_async_launch.py',
        ])),
        launch_arguments={
            'slam_params_file': LaunchConfiguration('slam_params_file'),
            'use_sim_time': 'true',
            'autostart': 'true',
            'use_lifecycle_manager': 'false',
        }.items(),
    )
    scan_filter = Node(
        package='laser_filters', executable='scan_to_scan_filter_chain',
        output='screen', parameters=[LaunchConfiguration('scan_filter_params_file')],
        remappings=[('scan', '/scan'), ('scan_filtered', '/scan/slam')],
    )
    return LaunchDescription(arguments + [local_state, scan_filter, mapper])
