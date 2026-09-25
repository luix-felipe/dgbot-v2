"""Start the sole DGBOT command authority with explicit profile parameters."""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch.substitutions import PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    config = LaunchConfiguration('config')
    node = Node(
        package='dgbot_safety',
        executable='command_safety',
        name='command_safety',
        output='screen',
        parameters=[
            config,
            {
                'use_sim_time': ParameterValue(
                    LaunchConfiguration('use_sim_time'), value_type=bool),
                'enabled_on_start': ParameterValue(
                    LaunchConfiguration('enabled_on_start'), value_type=bool),
                'allow_test_source': ParameterValue(
                    LaunchConfiguration('allow_test_source'), value_type=bool),
                'require_estop_heartbeat': ParameterValue(
                    LaunchConfiguration('require_estop_heartbeat'), value_type=bool),
            },
        ],
    )
    return LaunchDescription([
        DeclareLaunchArgument(
            'config',
            default_value=PathJoinSubstitution([
                FindPackageShare('dgbot_safety'), 'config', 'safety.yaml']),
        ),
        DeclareLaunchArgument('use_sim_time', default_value='false'),
        DeclareLaunchArgument('enabled_on_start', default_value='true'),
        DeclareLaunchArgument('allow_test_source', default_value='false'),
        DeclareLaunchArgument('require_estop_heartbeat', default_value='false'),
        node,
    ])
