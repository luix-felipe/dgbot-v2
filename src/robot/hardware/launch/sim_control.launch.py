"""Launch the DGBOT wheel controllers in Gazebo Harmonic."""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch.substitutions import PathJoinSubstitution

from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


CONTROLLER_REMAPS = (
    '--ros-args -p use_sim_time:=true '
    '-r ~/reference:=cmd_vel/safe '
    '-r ~/odometry:=odom/raw '
    '-r ~/tf_odometry:=/tf'
)


def generate_launch_description():
    """Compose the validated world with one Gazebo ros2_control backend."""
    hardware_share = FindPackageShare('dgbot_hardware')
    description_share = FindPackageShare('dgbot_description')

    default_model = PathJoinSubstitution([
        hardware_share,
        'urdf',
        'dgbot_sim.urdf.xacro',
    ])
    default_world = PathJoinSubstitution([
        description_share,
        'worlds',
        'minimal_world.sdf',
    ])

    simulation = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            PathJoinSubstitution([
                description_share,
                'launch',
                'simulation.launch.py',
            ])
        ),
        launch_arguments={
            'model': LaunchConfiguration('model'),
            'xacro_args': [
                'payload_mass:=', LaunchConfiguration('payload_mass'),
                ' mecanum_contact:=true',
            ],
            'world': LaunchConfiguration('world'),
            'world_name': LaunchConfiguration('world_name'),
            'gui': LaunchConfiguration('gui'),
            'headless': LaunchConfiguration('headless'),
            'paused': LaunchConfiguration('paused'),
            'x': LaunchConfiguration('x'),
            'y': LaunchConfiguration('y'),
            'z': LaunchConfiguration('z'),
            'roll': LaunchConfiguration('roll'),
            'pitch': LaunchConfiguration('pitch'),
            'yaw': LaunchConfiguration('yaw'),
        }.items(),
    )

    joint_state_spawner = Node(
        package='controller_manager',
        executable='spawner',
        output='screen',
        arguments=[
            'joint_state_broadcaster',
            '--controller-manager', '/controller_manager',
            '--controller-manager-timeout', '60.0',
            '--switch-timeout', '30.0',
        ],
    )

    mecanum_spawner = Node(
        package='controller_manager',
        executable='spawner',
        output='screen',
        arguments=[
            'mecanum_drive_controller',
            '--controller-manager', '/controller_manager',
            '--controller-manager-timeout', '60.0',
            '--switch-timeout', '30.0',
            '--controller-ros-args', [
                CONTROLLER_REMAPS,
                ' -p enable_odom_tf:=', LaunchConfiguration('enable_odom_tf'),
            ],
        ],
    )

    arguments = [
        DeclareLaunchArgument('model', default_value=default_model),
        DeclareLaunchArgument(
            'payload_mass',
            default_value='0.0',
            description='Optional simulated payload mass in kilograms.',
        ),
        DeclareLaunchArgument('world', default_value=default_world),
        DeclareLaunchArgument('world_name', default_value='minimal_world'),
        DeclareLaunchArgument('gui', default_value='true'),
        DeclareLaunchArgument('headless', default_value='false'),
        DeclareLaunchArgument('paused', default_value='false'),
        DeclareLaunchArgument('x', default_value='0.0'),
        DeclareLaunchArgument('y', default_value='0.0'),
        DeclareLaunchArgument('z', default_value='0.001'),
        DeclareLaunchArgument('roll', default_value='0.0'),
        DeclareLaunchArgument('pitch', default_value='0.0'),
        DeclareLaunchArgument('yaw', default_value='0.0'),
        DeclareLaunchArgument(
            'enable_odom_tf',
            default_value='true',
            description=(
                'Let the wheel controller publish odom -> base_footprint. '
                'Set false when an EKF owns this transform.'
            ),
        ),
    ]

    return LaunchDescription(arguments + [
        simulation,
        joint_state_spawner,
        mecanum_spawner,
    ])
