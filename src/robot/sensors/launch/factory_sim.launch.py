"""Launch the complete DGBOT simulation in the factory world with RViz."""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.actions import IncludeLaunchDescription
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch.substitutions import PathJoinSubstitution

from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    """Compose the existing sensor simulation and one RViz observer."""
    # Package-share substitutions keep paths valid in build and install trees.
    sensor_share = FindPackageShare('dgbot_sensors')
    description_share = FindPackageShare('dgbot_description')

    default_model = PathJoinSubstitution([
        sensor_share,
        'urdf',
        'dgbot_sim_sensors.urdf.xacro',
    ])
    default_world = PathJoinSubstitution([
        description_share,
        'worlds',
        'factory_floor.sdf',
    ])
    default_rviz_config = PathJoinSubstitution([
        sensor_share,
        'rviz',
        'factory.rviz',
    ])

    # Reuse the validated simulation; do not create a second control or TF owner.
    complete_simulation = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            PathJoinSubstitution([
                sensor_share,
                'launch',
                'sim_sensors.launch.py',
            ])
        ),
        # Forward the public arguments so this wrapper remains configurable.
        launch_arguments={
            'model': LaunchConfiguration('model'),
            'payload_mass': LaunchConfiguration('payload_mass'),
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
            'enable_odom_tf': LaunchConfiguration('enable_odom_tf'),
        }.items(),
    )

    # RViz observes ROS topics; Gazebo remains the physics and sensor source.
    rviz = Node(
        package='rviz2',
        executable='rviz2',
        name='rviz2',
        output='screen',
        arguments=['-d', LaunchConfiguration('rviz_config')],
        parameters=[{'use_sim_time': True}],
        condition=IfCondition(LaunchConfiguration('launch_rviz')),
    )

    # Defaults place the robot in the open east aisle, facing the rack rows.
    arguments = [
        DeclareLaunchArgument(
            'model', default_value=default_model,
            description='Absolute path to the complete simulated DGBOT XACRO.',
        ),
        DeclareLaunchArgument(
            'payload_mass', default_value='0.0',
            description='Optional simulated payload mass in kilograms.',
        ),
        DeclareLaunchArgument(
            'world', default_value=default_world,
            description='Absolute path to the Gazebo factory SDF.',
        ),
        DeclareLaunchArgument(
            'world_name', default_value='factory_floor',
            description='World name used by Gazebo services.',
        ),
        DeclareLaunchArgument(
            'gui', default_value='true',
            description='Start the Gazebo graphical client.',
        ),
        DeclareLaunchArgument(
            'headless', default_value='false',
            description='Run the Gazebo server without a rendering window.',
        ),
        DeclareLaunchArgument(
            'paused', default_value='false',
            description='Start Gazebo with physics paused.',
        ),
        DeclareLaunchArgument(
            'launch_rviz', default_value='true',
            description='Start RViz with the factory observer profile.',
        ),
        DeclareLaunchArgument(
            'rviz_config', default_value=default_rviz_config,
            description='Absolute path to the RViz configuration.',
        ),
        DeclareLaunchArgument(
            'x', default_value='4.0',
            description='Initial robot X position in metres.',
        ),
        DeclareLaunchArgument(
            'y', default_value='0.0',
            description='Initial robot Y position in metres.',
        ),
        DeclareLaunchArgument(
            'z', default_value='0.001',
            description='Initial robot Z position in metres.',
        ),
        DeclareLaunchArgument(
            'roll', default_value='0.0',
            description='Initial robot roll in radians.',
        ),
        DeclareLaunchArgument(
            'pitch', default_value='0.0',
            description='Initial robot pitch in radians.',
        ),
        DeclareLaunchArgument(
            'yaw', default_value='3.14159265359',
            description='Initial robot yaw in radians.',
        ),
        DeclareLaunchArgument(
            'enable_odom_tf', default_value='true',
            description=(
                'Forward wheel-controller TF authority; disable for EKF profiles.'
            ),
        ),
    ]

    # Declare arguments first so substitutions resolve when the launch executes.
    return LaunchDescription(arguments + [complete_simulation, rviz])
