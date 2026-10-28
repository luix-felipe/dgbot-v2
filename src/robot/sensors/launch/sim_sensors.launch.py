"""Compose Gazebo wheels/sensors for factory, EKF, SLAM and Nav2 profiles.

This is the simulation domain entry point, not the planned physical sensor bench.
"""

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

    sensor_bridge = Node(
        package='ros_gz_bridge',
        executable='parameter_bridge',
        name='sensor_bridge',
        output='screen',
        parameters=[{'config_file': bridge_config}],
    )

    # Gazebo Harmonic labels the RGB-D cloud as optical without rotating its
    # native +X-forward values. This node performs the missing axis conversion.
    # Never reuse it automatically after a physical camera's optical output.
    point_cloud_corrector = Node(
        package='dgbot_sensors',
        executable='rgbd_point_cloud_corrector',
        name='rgbd_point_cloud_corrector',
        output='screen',
        parameters=[{
            'input_topic': '/camera/depth/points_raw',
            'output_topic': '/camera/depth/points',
            'optical_frame_id': 'camera_color_optical_frame',
        }],
    )

    arguments = [
        DeclareLaunchArgument('model', default_value=default_model),
        DeclareLaunchArgument('payload_mass', default_value='0.0'),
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
        DeclareLaunchArgument('enable_odom_tf', default_value='true',
            description=(
                'Forward wheel-controller TF authority; disable for EKF profiles.'
            ),
        ),
    ]

    return LaunchDescription(
        arguments + [wheel_backend, sensor_bridge, point_cloud_corrector]
    )
