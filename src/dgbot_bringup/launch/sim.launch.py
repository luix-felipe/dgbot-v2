"""Launch the complete DGBOT simulation profile."""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare
import xacro


def generate_launch_description():
    """Compose simulation, localization, navigation, and visualization."""
    pkg_description = get_package_share_directory('dgbot_description')
    pkg_localization = get_package_share_directory('dgbot_localization')
    pkg_navigation = get_package_share_directory('dgbot_navigation')
    pkg_ros_gz_sim = get_package_share_directory('ros_gz_sim')

    xacro_file = os.path.join(
        pkg_description,
        'urdf',
        'dgbot_level0.urdf.xacro',
    )
    robot_description = xacro.process_file(xacro_file).toxml()

    robot_state_publisher = Node(
        package='robot_state_publisher',
        executable='robot_state_publisher',
        output='screen',
        parameters=[{
            'robot_description': robot_description,
            'use_sim_time': True,
        }],
    )

    default_world_path = os.path.join(
        pkg_description,
        'worlds',
        'factory_floor.sdf',
    )
    world = LaunchConfiguration('world')
    declare_world = DeclareLaunchArgument(
        'world',
        default_value=default_world_path,
        description='Full path to the Gazebo Harmonic world SDF',
    )

    gazebo = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(os.path.join(
            pkg_ros_gz_sim,
            'launch',
            'gz_sim.launch.py',
        )),
        launch_arguments={'gz_args': ['-r ', world]}.items(),
    )

    # The Z offset prevents the wheels from spawning inside the floor.
    spawn_entity = Node(
        package='ros_gz_sim',
        executable='create',
        arguments=[
            '-topic', 'robot_description',
            '-name', 'dgbot',
            '-x', '-6.5',
            '-y', '-4.5',
            '-z', '0.1',
        ],
        output='screen',
    )

    bridge = Node(
        package='ros_gz_bridge',
        executable='parameter_bridge',
        arguments=[
            '/clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock',
            '/scan@sensor_msgs/msg/LaserScan[gz.msgs.LaserScan',
            '/cmd_vel@geometry_msgs/msg/Twist]gz.msgs.Twist',
            '/odom@nav_msgs/msg/Odometry[gz.msgs.Odometry',
            '/joint_states@sensor_msgs/msg/JointState[gz.msgs.Model',
            '/tf@tf2_msgs/msg/TFMessage[gz.msgs.Pose_V',
            '/imu/data@sensor_msgs/msg/Imu[gz.msgs.IMU',
            '/camera/image_raw@sensor_msgs/msg/Image[gz.msgs.Image',
            '/camera/depth_image@sensor_msgs/msg/Image[gz.msgs.Image',
            '/camera/points@sensor_msgs/msg/PointCloud2'
            '[gz.msgs.PointCloudPacked',
            '/camera/camera_info@sensor_msgs/msg/CameraInfo'
            '[gz.msgs.CameraInfo',
        ],
        output='screen',
    )

    rviz = Node(
        package='rviz2',
        executable='rviz2',
        arguments=[
            '-d',
            os.path.join(pkg_description, 'rviz', 'base_link.rviz'),
        ],
        parameters=[{'use_sim_time': True}],
    )

    ekf_config_path = os.path.join(
        pkg_localization,
        'config',
        'sim',
        'ekf.yaml',
    )
    ekf = Node(
        package='robot_localization',
        executable='ekf_node',
        name='ekf_filter_node',
        output='screen',
        parameters=[ekf_config_path, {'use_sim_time': True}],
        remappings=[('odometry/filtered', '/odometry/filtered')],
    )

    slam_params_path = os.path.join(
        pkg_localization,
        'config',
        'sim',
        'slam_params.yaml',
    )
    slam = IncludeLaunchDescription(
        PythonLaunchDescriptionSource([
            FindPackageShare('slam_toolbox'),
            '/launch/online_async_launch.py',
        ]),
        launch_arguments={
            'slam_params_file': slam_params_path,
            'use_sim_time': 'true',
        }.items(),
    )

    navigation = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(os.path.join(
            pkg_navigation,
            'launch',
            'navigation.launch.py',
        )),
        launch_arguments={
            'use_sim_time': 'true',
            'params_file': os.path.join(
                pkg_navigation,
                'config',
                'sim',
                'nav2_params.yaml',
            ),
        }.items(),
    )

    return LaunchDescription([
        declare_world,
        gazebo,
        robot_state_publisher,
        spawn_entity,
        bridge,
        ekf,
        slam,
        navigation,
        rviz,
    ])
