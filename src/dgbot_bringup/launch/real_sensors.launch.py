import os

import xacro
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch_ros.actions import Node


def generate_launch_description():
    pkg_bringup = get_package_share_directory('dgbot_bringup')
    pkg_description = get_package_share_directory('dgbot_description')
    pkg_sensors = get_package_share_directory('dgbot_sensors')

    xacro_file = os.path.join(
        pkg_description,
        'urdf',
        'dgbot_level0.urdf.xacro'
    )
    robot_description = xacro.process_file(xacro_file).toxml()

    robot_state_publisher = Node(
        package='robot_state_publisher',
        executable='robot_state_publisher',
        output='screen',
        parameters=[{
            'robot_description': robot_description,
            'use_sim_time': False,
        }]
    )

    olei_lidar = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(os.path.join(
            pkg_sensors,
            'launch',
            'olei_lr_1bs5h.launch.py'
        ))
    )

    realsense_camera = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(os.path.join(
            pkg_sensors,
            'launch',
            'realsense_d455.launch.py'
        ))
    )

    rviz = Node(
        package='rviz2',
        executable='rviz2',
        output='screen',
        arguments=[
            '-d',
            os.path.join(
                pkg_description,
                'rviz',
                'base_link.rviz'
            )
        ],
        parameters=[{
            'use_sim_time': False,
        }]
    )

    return LaunchDescription([
        robot_state_publisher,
        olei_lidar,
        realsense_camera,
        rviz,
    ])