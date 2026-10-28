"""Constrained synthetic replay; no physical acquisition or mobile-base TF."""

from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess, OpaqueFunction, RegisterEventHandler, Shutdown
from launch.event_handlers import OnProcessExit
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node

from dgbot_sensors.bench import load_policy, preflight, replay_arguments


def _finished(event, _context):
    if event.returncode != 0:
        raise RuntimeError(f'Synthetic sensor replay failed: {event.returncode}')
    return [Shutdown(reason='Synthetic sensor replay completed; no physical release')]


def _compose(context):
    share = Path(get_package_share_directory('dgbot_sensors'))
    params = load_policy(LaunchConfiguration('policy_file').perform(context))
    command = replay_arguments(LaunchConfiguration('bag').perform(context), share/'config/replay_qos.yaml')
    preflight()
    params.update(source_mode='replay', use_sim_time=True)
    monitor = Node(package='dgbot_sensors', executable='sensors_health_monitor',
                   name='sensors_health_monitor', namespace='/sensors/replay',
                   output='screen', parameters=[params])
    player = ExecuteProcess(cmd=command, output='screen')
    return [RegisterEventHandler(OnProcessExit(target_action=player, on_exit=_finished)), monitor, player]


def generate_launch_description():
    path = Path(get_package_share_directory('dgbot_sensors')) / 'config/offline_health.yaml'
    return LaunchDescription([
        DeclareLaunchArgument('bag', description='Synthetic bag directory with fixture-manifest.yaml'),
        DeclareLaunchArgument('policy_file', default_value=str(path)),
        OpaqueFunction(function=_compose),
    ])
