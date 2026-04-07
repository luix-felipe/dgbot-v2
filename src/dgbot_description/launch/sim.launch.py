import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch_ros.actions import Node
import xacro

def generate_launch_description():
    pkg_path = get_package_share_directory('dgbot_description')
    
    xacro_file = os.path.join(pkg_path, 'urdf', 'dgbot_level0.urdf.xacro')
    robot_description_raw = xacro.process_file(xacro_file).toxml()

    node_robot_state_publisher = Node(
        package='robot_state_publisher',
        executable='robot_state_publisher',
        output='screen',
        parameters=[{'robot_description': robot_description_raw, 'use_sim_time': True}]
    )

    ros_gz_sim_pkg = get_package_share_directory('ros_gz_sim')
    gazebo = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(os.path.join(ros_gz_sim_pkg, 'launch', 'gz_sim.launch.py')),
        launch_arguments={'gz_args': 'empty.sdf -r'}.items() 
    )

    spawn_entity = Node(
        package='ros_gz_sim',
        executable='create',
        arguments=['-topic', 'robot_description', '-name', 'dgbot', '-z', '0.1'],
        output='screen'
    )

    bridge = Node(
        package='ros_gz_bridge',
        executable='parameter_bridge',
        arguments=[
            '/clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock',
            '/scan@sensor_msgs/msg/LaserScan[gz.msgs.LaserScan',
            '/cmd_vel@geometry_msgs/msg/Twist]gz.msgs.Twist',
            '/odom@nav_msgs/msg/Odometry[gz.msgs.Odometry',
            '/tf@tf2_msgs/msg/TFMessage[gz.msgs.Pose_V'
        ],
        output='screen'
    )

    node_velocity_smoother = Node(
        package='nav2_velocity_smoother',
        executable='velocity_smoother',
        name='velocity_smoother',
        parameters=[{
            'smoothing_frequency': 20.0,      # Calcula a rampa a 20Hz
            'max_velocity': [0.5, 0.5, 1.0],  # [v_x, v_y, omega_z]
            'min_velocity': [-0.5, -0.5, -1.0],
            'max_accel': [0.2, 0.2, 0.5],     # Aceleração suave de 0.2 m/s²
            'max_decel': [0.6, 0.6, 0.8],     # Frenagem mais firme (0.6 m/s²), mas finita
            'odom_topic': 'odom',
            'feedback': 'OPEN_LOOP'
        }],
        remappings=[
            ('cmd_vel', '/cmd_vel_raw'),      # Entrada: Escuta o tópico bruto
            ('smoothed', '/cmd_vel')          # Saída: Publica no tópico do Gazebo
        ],
        output='screen'
    )

    node_rviz = Node(
        package='rviz2',
        executable='rviz2',
        arguments=['-d', os.path.join(pkg_path, 'rviz', 'view_robot.rviz')],
        parameters=[{'use_sim_time': True}]
    )

    return LaunchDescription([
        node_robot_state_publisher, gazebo, spawn_entity, bridge, node_rviz, node_velocity_smoother
    ])