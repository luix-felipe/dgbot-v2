"""Inspect the DGBOT description without simulation or actuators."""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.conditions import IfCondition, UnlessCondition
from launch.substitutions import Command, LaunchConfiguration
from launch.substitutions import PathJoinSubstitution

from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    """Build the model-inspection launch description."""
    package_share = FindPackageShare('dgbot_description')
    default_model = PathJoinSubstitution([
        package_share,
        'urdf',
        'dgbot.urdf.xacro',
    ])

    model = LaunchConfiguration('model')
    use_sim_time = LaunchConfiguration('use_sim_time')
    use_gui = LaunchConfiguration('use_joint_state_publisher_gui')
    launch_rviz = LaunchConfiguration('launch_rviz')

    robot_description = ParameterValue(
        Command(['xacro', ' ', model, ' ', LaunchConfiguration('xacro_args')]),
        value_type=str,
    )

    return LaunchDescription([
        DeclareLaunchArgument(
            'model',
            default_value=default_model,
            description='Absolute path to the main DGBOT XACRO file.',
        ),
        DeclareLaunchArgument(
            'xacro_args',
            default_value='',
            description='Optional space-separated Xacro name/value mappings.',
        ),
        DeclareLaunchArgument(
            'use_sim_time',
            default_value='false',
            description='Use the simulation clock.',
        ),
        DeclareLaunchArgument(
            'use_joint_state_publisher_gui',
            default_value='true',
            description='Use the joint-state publisher graphical interface.',
        ),
        DeclareLaunchArgument(
            'launch_rviz',
            default_value='true',
            description='Start RViz with the description inspection view.',
        ),
        Node(
            package='robot_state_publisher',
            executable='robot_state_publisher',
            parameters=[{
                'robot_description': robot_description,
                'use_sim_time': use_sim_time,
            }],
            output='screen',
        ),
        Node(
            package='joint_state_publisher_gui',
            executable='joint_state_publisher_gui',
            condition=IfCondition(use_gui),
            parameters=[{'use_sim_time': use_sim_time}],
        ),
        Node(
            package='joint_state_publisher',
            executable='joint_state_publisher',
            condition=UnlessCondition(use_gui),
            parameters=[{'use_sim_time': use_sim_time}],
        ),
        Node(
            package='rviz2',
            executable='rviz2',
            arguments=[
                '-d',
                PathJoinSubstitution([
                    package_share,
                    'rviz',
                    'description.rviz',
                ]),
            ],
            condition=IfCondition(launch_rviz),
            parameters=[{'use_sim_time': use_sim_time}],
            output='screen',
        ),
    ])
