"""Compose factory simulation, EKF, passive health monitoring and logical safety."""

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
    """Reuse the sensor profile with one odom TF authority and localization RViz."""
    localization_share = FindPackageShare('dgbot_localization')
    sensor_share = FindPackageShare('dgbot_sensors')
    safety_share = FindPackageShare('dgbot_safety')

    ekf_config = PathJoinSubstitution([
        localization_share, 'config', 'ekf.yaml',
    ])
    bridge_config = PathJoinSubstitution([
        localization_share, 'config', 'ground_truth_bridge.yaml',
    ])
    default_rviz_config = PathJoinSubstitution([
        localization_share, 'rviz', 'localization.rviz',
    ])

    factory_simulation = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            PathJoinSubstitution([
                sensor_share, 'launch', 'factory_sim.launch.py',
            ])
        ),
        launch_arguments={
            'payload_mass': LaunchConfiguration('payload_mass'),
            'gui': LaunchConfiguration('gui'),
            'headless': LaunchConfiguration('headless'),
            'paused': LaunchConfiguration('paused'),
            'launch_rviz': LaunchConfiguration('launch_rviz'),
            'rviz_config': LaunchConfiguration('rviz_config'),
            'x': LaunchConfiguration('x'),
            'y': LaunchConfiguration('y'),
            'z': LaunchConfiguration('z'),
            'roll': LaunchConfiguration('roll'),
            'pitch': LaunchConfiguration('pitch'),
            'yaw': LaunchConfiguration('yaw'),
            # The EKF below is the only odom -> base_footprint authority.
            'enable_odom_tf': 'false',
        }.items(),
    )

    # Validation reference only: ground truth is not an EKF measurement or a
    # second odom TF authority. Production inputs remain wheel odometry and IMU.
    ground_truth_bridge = Node(
        package='ros_gz_bridge',
        executable='parameter_bridge',
        name='localization_ground_truth_bridge',
        output='screen',
        parameters=[{'config_file': bridge_config}],
    )

    ekf = Node(
        package='robot_localization',
        executable='ekf_node',
        name='ekf_filter_node',
        output='screen',
        parameters=[
            ekf_config,
            {
                'use_sim_time': True,
                'odom0': LaunchConfiguration('odometry_topic'),
                'imu0': LaunchConfiguration('imu_topic'),
            },
        ],
        remappings=[
            ('odometry/filtered', '/odometry/filtered'),
            ('cmd_vel', '/cmd_vel/safe'),
        ],
        condition=IfCondition(LaunchConfiguration('launch_ekf')),
    )

    health_monitor = Node(
        package='dgbot_localization',
        executable='localization_health_monitor',
        name='localization_health_monitor',
        output='screen',
        parameters=[
            PathJoinSubstitution([localization_share, 'config', 'health.yaml']),
            {
                'use_sim_time': True,
                'odometry_topic': LaunchConfiguration('odometry_topic'),
                'imu_topic': LaunchConfiguration('imu_topic'),
            },
        ],
    )

    safety = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(PathJoinSubstitution([
            safety_share, 'launch', 'safety.launch.py',
        ])),
        launch_arguments={
            'use_sim_time': 'true',
            'allow_test_source': LaunchConfiguration('allow_test_source'),
            'require_estop_heartbeat': 'false',
            'enabled_on_start': LaunchConfiguration('safety_enabled_on_start'),
        }.items(),
    )

    # Standalone simulation defaults to logical safety enabled. Integrated
    # bringup overrides this to false until its supervisor establishes readiness.
    # Neither mode authorizes physical actuation.
    arguments = [
        DeclareLaunchArgument('safety_enabled_on_start', default_value='true',
                             description='Bringup supervisor starts safety disabled until ready.'),
        DeclareLaunchArgument('payload_mass', default_value='0.0'),
        DeclareLaunchArgument('gui', default_value='true'),
        DeclareLaunchArgument('headless', default_value='false'),
        DeclareLaunchArgument('paused', default_value='false'),
        DeclareLaunchArgument('launch_rviz', default_value='true'),
        DeclareLaunchArgument('rviz_config', default_value=default_rviz_config),
        DeclareLaunchArgument('odometry_topic', default_value='/odom/raw'),
        DeclareLaunchArgument('imu_topic', default_value='/imu/data'),
        DeclareLaunchArgument(
            'launch_ekf', default_value='true',
            description='Disable only when an isolated validation runner owns the EKF.',
        ),
        DeclareLaunchArgument(
            'allow_test_source', default_value='false',
            description='Enable /cmd_vel/test only in an isolated validation profile.',
        ),
        DeclareLaunchArgument('x', default_value='4.0'),
        DeclareLaunchArgument('y', default_value='0.0'),
        DeclareLaunchArgument('z', default_value='0.001'),
        DeclareLaunchArgument('roll', default_value='0.0'),
        DeclareLaunchArgument('pitch', default_value='0.0'),
        DeclareLaunchArgument('yaw', default_value='3.14159265359'),
    ]

    return LaunchDescription(arguments + [
        factory_simulation,
        ground_truth_bridge,
        ekf,
        health_monitor,
        safety,
    ])
