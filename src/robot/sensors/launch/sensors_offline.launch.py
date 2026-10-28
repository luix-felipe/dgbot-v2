"""Passive synthetic sensor instrument; no drivers, fake robot or actuator nodes."""

from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, OpaqueFunction
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node

from dgbot_sensors.bench import load_policy, preflight


def _compose(context):
    params = load_policy(LaunchConfiguration('policy_file').perform(context))
    preflight()
    return [Node(package='dgbot_sensors', executable='sensors_health_monitor',
                 name='sensors_health_monitor', namespace='/sensors/offline',
                 output='screen', parameters=[params])]


def generate_launch_description():
    path = Path(get_package_share_directory('dgbot_sensors')) / 'config/offline_health.yaml'
    return LaunchDescription([
        DeclareLaunchArgument('policy_file', default_value=str(path)),
        OpaqueFunction(function=_compose),
    ])
