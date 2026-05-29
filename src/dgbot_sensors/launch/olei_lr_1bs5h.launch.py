import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    pkg_sensors = get_package_share_directory('dgbot_sensors')

    params_file = LaunchConfiguration('params_file')

    declare_params_file = DeclareLaunchArgument(
        'params_file',
        default_value=os.path.join(
            pkg_sensors,
            'config',
            'real',
            'olei_lr_1bs5h.yaml'
        ),
        description='Full path to the OLEI LR-1BS5H driver parameter file'
    )

    olei_driver = Node(
        package='dgbot_sensors',
        executable='olei_lr_1bs5h_driver',
        name='olei_lr_1bs5h_driver',
        output='screen',
        parameters=[params_file],
    )

    return LaunchDescription([
        declare_params_file,
        olei_driver,
    ])
