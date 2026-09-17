"""Launch the DGBOT wheel controllers with the ros2_control GenericSystem."""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import Command
from launch.substitutions import LaunchConfiguration
from launch.substitutions import PathJoinSubstitution

from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue
from launch_ros.substitutions import FindPackageShare


CONTROLLER_REMAPS = (
    '--ros-args '
    '-r ~/reference:=cmd_vel/safe '
    '-r ~/odometry:=odom/raw '
    '-r ~/tf_odometry:=/tf'
)


def generate_launch_description():
    """Start the model, mock hardware, broadcaster, and Mecanum controller."""
    package_share = FindPackageShare('dgbot_hardware')
    default_model = PathJoinSubstitution([
        package_share,
        'urdf',
        'dgbot_mock.urdf.xacro',
    ])
    controllers = PathJoinSubstitution([
        package_share,
        'config',
        'controllers.yaml',
    ])

    model = LaunchConfiguration('model')
    robot_description = ParameterValue(
        Command([
            'xacro', ' ', model,
            ' payload_mass:=', LaunchConfiguration('payload_mass'),
        ]),
        value_type=str,
    )

    robot_state_publisher = Node(
        package='robot_state_publisher',
        executable='robot_state_publisher',
        output='screen',
        parameters=[{
            'robot_description': robot_description,
            'use_sim_time': False,
        }],
    )

    controller_manager = Node(
        package='controller_manager',
        executable='ros2_control_node',
        name='controller_manager',
        output='screen',
        parameters=[
            {'robot_description': robot_description, 'use_sim_time': False},
            controllers,
        ],
    )

    joint_state_spawner = Node(
        package='controller_manager',
        executable='spawner',
        output='screen',
        arguments=[
            'joint_state_broadcaster',
            '--controller-manager', '/controller_manager',
            '--controller-manager-timeout', '30.0',
        ],
    )

    mecanum_spawner = Node(
        package='controller_manager',
        executable='spawner',
        output='screen',
        arguments=[
            'mecanum_drive_controller',
            '--controller-manager', '/controller_manager',
            '--controller-manager-timeout', '30.0',
            '--controller-ros-args', [
                CONTROLLER_REMAPS,
                ' -p enable_odom_tf:=', LaunchConfiguration('enable_odom_tf'),
            ],
        ],
    )

    return LaunchDescription([
        DeclareLaunchArgument(
            'model',
            default_value=default_model,
            description='Absolute path to the mock-enabled DGBOT XACRO.',
        ),
        DeclareLaunchArgument(
            'payload_mass',
            default_value='0.0',
            description='Optional simulated payload mass in kilograms.',
        ),
        DeclareLaunchArgument(
            'enable_odom_tf',
            default_value='true',
            description=(
                'Let the wheel controller publish odom -> base_footprint. '
                'Set false when an EKF owns this transform.'
            ),
        ),
        robot_state_publisher,
        controller_manager,
        joint_state_spawner,
        mecanum_spawner,
    ])
