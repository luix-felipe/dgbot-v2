"""Launch the stationary DGBOT model in a minimal Gazebo Harmonic world."""

import shlex

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.actions import IncludeLaunchDescription
from launch.actions import LogInfo
from launch.actions import OpaqueFunction
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import Command
from launch.substitutions import LaunchConfiguration
from launch.substitutions import PathJoinSubstitution

from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue
from launch_ros.substitutions import FindPackageShare


def _is_true(value):
    return value.strip().lower() in {'1', 'true', 'yes', 'on'}


def _launch_gazebo(context):
    """Build Gazebo arguments after resolving launch configurations."""
    world = LaunchConfiguration('world').perform(context)
    gui = _is_true(LaunchConfiguration('gui').perform(context))
    headless = _is_true(LaunchConfiguration('headless').perform(context))
    paused = _is_true(LaunchConfiguration('paused').perform(context))

    arguments = []
    if headless or not gui:
        arguments.append('-s')
    if not paused:
        arguments.append('-r')
    arguments.extend(['-v', '3', shlex.quote(world)])

    gazebo = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            PathJoinSubstitution([
                FindPackageShare('ros_gz_sim'),
                'launch',
                'gz_sim.launch.py',
            ])
        ),
        launch_arguments={
            'gz_args': ' '.join(arguments),
            'on_exit_shutdown': 'true',
        }.items(),
    )

    return [
        LogInfo(msg=f'Gazebo arguments: {" ".join(arguments)}'),
        gazebo,
    ]


def generate_launch_description():
    """Build the minimal, controller-free simulation launch description."""
    package_share = FindPackageShare('dgbot_description')
    default_model = PathJoinSubstitution([
        package_share,
        'urdf',
        'dgbot.urdf.xacro',
    ])
    default_world = PathJoinSubstitution([
        package_share,
        'worlds',
        'minimal_world.sdf',
    ])

    model = LaunchConfiguration('model')
    world_name = LaunchConfiguration('world_name')

    robot_description = ParameterValue(
        Command(['xacro', ' ', model, ' ', LaunchConfiguration('xacro_args')]),
        value_type=str,
    )

    robot_state_publisher = Node(
        package='robot_state_publisher',
        executable='robot_state_publisher',
        output='screen',
        parameters=[{
            'robot_description': robot_description,
            'use_sim_time': True,
        }],
    )

    spawn_model = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            PathJoinSubstitution([
                FindPackageShare('ros_gz_sim'),
                'launch',
                'gz_spawn_model.launch.py',
            ])
        ),
        launch_arguments={
            'world': world_name,
            'topic': 'robot_description',
            'entity_name': 'dgbot',
            'allow_renaming': 'false',
            'x': LaunchConfiguration('x'),
            'y': LaunchConfiguration('y'),
            'z': LaunchConfiguration('z'),
            'R': LaunchConfiguration('roll'),
            'P': LaunchConfiguration('pitch'),
            'Y': LaunchConfiguration('yaw'),
        }.items(),
    )

    clock_bridge = Node(
        package='ros_gz_bridge',
        executable='parameter_bridge',
        name='clock_bridge',
        arguments=['/clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock'],
        output='screen',
    )

    arguments = [
        DeclareLaunchArgument(
            'model',
            default_value=default_model,
            description='Absolute path to the DGBOT XACRO file.',
        ),
        DeclareLaunchArgument(
            'xacro_args',
            default_value='',
            description='Optional space-separated Xacro name/value mappings.',
        ),
        DeclareLaunchArgument(
            'world',
            default_value=default_world,
            description='Absolute path to the Gazebo world SDF.',
        ),
        DeclareLaunchArgument(
            'world_name',
            default_value='minimal_world',
            description='Gazebo world name used by the spawn service.',
        ),
        DeclareLaunchArgument(
            'gui',
            default_value='true',
            description='Start the Gazebo graphical client.',
        ),
        DeclareLaunchArgument(
            'headless',
            default_value='false',
            description='Run only the Gazebo server; overrides gui.',
        ),
        DeclareLaunchArgument(
            'paused',
            default_value='false',
            description='Start Gazebo paused.',
        ),
        DeclareLaunchArgument('x', default_value='0.0'),
        DeclareLaunchArgument('y', default_value='0.0'),
        DeclareLaunchArgument('z', default_value='0.001'),
        DeclareLaunchArgument('roll', default_value='0.0'),
        DeclareLaunchArgument('pitch', default_value='0.0'),
        DeclareLaunchArgument('yaw', default_value='0.0'),
    ]

    return LaunchDescription(arguments + [
        OpaqueFunction(function=_launch_gazebo),
        robot_state_publisher,
        spawn_model,
        clock_bridge,
    ])
