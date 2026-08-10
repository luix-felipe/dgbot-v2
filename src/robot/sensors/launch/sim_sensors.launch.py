"""Launch wheel control and all simulated DGBOT sensors."""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch.substitutions import PathJoinSubstitution

from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    """Compose the sensor profile over the single Gazebo control backend."""
    sensor_share = FindPackageShare('dgbot_sensors')
    hardware_share = FindPackageShare('dgbot_hardware')

    default_model = PathJoinSubstitution([
        sensor_share,
        'urdf',
        'dgbot_sim_sensors.urdf.xacro',
    ])
    default_world = PathJoinSubstitution([
        sensor_share,
        'worlds',
        'sensor_world.sdf',
    ])
    bridge_config = PathJoinSubstitution([
        sensor_share,
        'config',
        'sim_bridge.yaml',
    ])

    wheel_backend = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            PathJoinSubstitution([
                hardware_share,
                'launch',
                'sim_control.launch.py',
            ])
        ),
        launch_arguments={
            'model': LaunchConfiguration('model'),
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

    sensor_bridge = Node(
        package='ros_gz_bridge',
        executable='parameter_bridge',
        name='sensor_bridge',
        output='screen',
        parameters=[{'config_file': bridge_config}],
    )

    arguments = [
        DeclareLaunchArgument('model', default_value=default_model),
        DeclareLaunchArgument('world', default_value=default_world),
        DeclareLaunchArgument('world_name', default_value='sensor_world'),
        DeclareLaunchArgument('gui', default_value='true'),
        DeclareLaunchArgument('headless', default_value='false'),
        DeclareLaunchArgument('paused', default_value='false'),
        DeclareLaunchArgument('x', default_value='0.0'),
        DeclareLaunchArgument('y', default_value='0.0'),
        DeclareLaunchArgument('z', default_value='0.001'),
        DeclareLaunchArgument('roll', default_value='0.0'),
        DeclareLaunchArgument('pitch', default_value='0.0'),
        DeclareLaunchArgument('yaw', default_value='0.0'),
    ]

    return LaunchDescription(arguments + [wheel_backend, sensor_bridge])
