"""Start the motion validator with its package configuration."""

from launch import LaunchDescription
from launch.substitutions import PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    """Build the launch description for the motion validator."""
    config_file = PathJoinSubstitution([
        FindPackageShare('dgbot_hardware'),
        'config',
        'motion_validation.yaml',
    ])

    motion_validator = Node(
        package='dgbot_hardware',
        executable='motion_validator',
        name='motion_validator',
        output='screen',
        parameters=[config_file],
    )

    return LaunchDescription([
        motion_validator,
    ])
