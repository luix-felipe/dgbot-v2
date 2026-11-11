"""Offline guard and IDLE mission client; no Nav2 server, fake sensors or actuators."""

from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, OpaqueFunction
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node

from dgbot_navigation.offline import load_policy, preflight


def _compose(context):
    policy = load_policy(LaunchConfiguration('policy_file').perform(context))
    preflight()
    return [Node(package='dgbot_navigation', executable=name, name=name,
                 namespace='/autonomy/offline', output='screen', parameters=[params])
            for name, params in policy.items()]


def generate_launch_description():
    default = Path(get_package_share_directory('dgbot_navigation'))/'config/offline_autonomy.yaml'
    return LaunchDescription([DeclareLaunchArgument('policy_file', default_value=str(default)),
                              OpaqueFunction(function=_compose)])
