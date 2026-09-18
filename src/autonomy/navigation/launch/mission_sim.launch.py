"""Explicit A -> B -> A profile; robot motion starts after automatic readiness."""
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import PathJoinSubstitution
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    return LaunchDescription([IncludeLaunchDescription(
        PythonLaunchDescriptionSource(PathJoinSubstitution([
            FindPackageShare('dgbot_navigation'), 'launch', 'navigation_sim.launch.py'])),
        launch_arguments={'run_mission': 'true'}.items(),
    )])
