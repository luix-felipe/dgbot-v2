import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare
from launch.substitutions import LaunchConfiguration
import xacro

def generate_launch_description():
    # 1. Resolução dos caminhos dos pacotes
    pkg_path = get_package_share_directory('dgbot_description')
    ros_gz_sim_pkg = get_package_share_directory('ros_gz_sim')
    
    # 2. Processamento do arquivo XACRO para XML puro
    xacro_file = os.path.join(pkg_path, 'urdf', 'dgbot_level0.urdf.xacro')
    robot_description_raw = xacro.process_file(xacro_file).toxml()

    # 3. Publicador de Estado do Robô (com Sim Time ativado)
    node_robot_state_publisher = Node(
        package='robot_state_publisher',
        executable='robot_state_publisher',
        output='screen',
        parameters=[{
            'robot_description': robot_description_raw, 
            'use_sim_time': True
        }]
    )

    # 4. Inicialização do Motor do Gazebo Harmonic
    world_path = os.path.join(
        get_package_share_directory('dgbot_description'),
        'worlds',
        'dgbot_world.sdf'
    ) 

    gazebo = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(os.path.join(ros_gz_sim_pkg, 'launch', 'gz_sim.launch.py')),
        launch_arguments={'gz_args': f'-r {world_path}'}.items()
    )

    # 5. Injeção do Modelo Físico no Gazebo
    # Nota: A posição Z=0.1 previne que as rodas "nasçam" dentro do chão antes do motor de física ligar
    spawn_entity = Node(
        package='ros_gz_sim',
        executable='create',
        arguments=['-topic', 'robot_description', '-name', 'dgbot', '-x', '1.5', '-y', '1.5', '-z', '0.1'],
        output='screen'
    )

    # 6. Ponte de Rede (Gazebo <-> ROS 2)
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
            # --- Adições da Sprint 2 ---
            '/imu/data@sensor_msgs/msg/Imu[gz.msgs.IMU',
            '/camera/image_raw@sensor_msgs/msg/Image[gz.msgs.Image',
            '/camera/depth_image@sensor_msgs/msg/Image[gz.msgs.Image',
            '/camera/points@sensor_msgs/msg/PointCloud2[gz.msgs.PointCloudPacked',
            '/camera/camera_info@sensor_msgs/msg/CameraInfo[gz.msgs.CameraInfo'
        ],
        output='screen'
    )

    # 7. Filtro Cinemático de Inércia (Velocity Smoother)
    #node_velocity_smoother = Node(
        #package='nav2_velocity_smoother',
        #executable='velocity_smoother',
        #name='velocity_smoother',
        #parameters=[{
        #    'smoothing_frequency': 20.0,
        #   'max_velocity': [0.5, 0.5, 1.0],
        #    'min_velocity': [-0.5, -0.5, -1.0],
        #    'max_accel': [0.2, 0.2, 0.5],
        #    'max_decel': [0.6, 0.6, 0.8],
        #    'odom_topic': 'odom',
        #    'feedback': 'OPEN_LOOP',
        #    'use_sim_time': True
        #}],
        #remappings=[
        #    ('cmd_vel', '/cmd_vel_raw'),
        #    ('smoothed', '/cmd_vel')
        #],
        #output='screen'
    #)

    # 8. Interface Visual (RViz2)
    node_rviz = Node(
        package='rviz2',
        executable='rviz2',
        arguments=['-d', os.path.join(pkg_path, 'rviz', 'view_robot.rviz')],
        parameters=[{'use_sim_time': True}]
    )

    # 9. Filtro de Kalman Estendido (Fusão Odom + IMU)
    ekf_config_path = os.path.join(
        get_package_share_directory('dgbot_localization'), 'config', 'ekf.yaml'
    )
    
    node_ekf = Node(
        package='robot_localization',
        executable='ekf_node',
        name='ekf_filter_node',
        output='screen',
        parameters=[ekf_config_path, {'use_sim_time': True}],
        remappings=[('odometry/filtered', '/odometry/filtered')]
    )

    # 10. SLAM Toolbox (mapeamento 2D assíncrono online)
    slam_params_path = os.path.join(
        get_package_share_directory('dgbot_localization'), 'config', 'slam_params.yaml'
    )

    slam = IncludeLaunchDescription(
        PythonLaunchDescriptionSource([
            FindPackageShare('slam_toolbox'),
            '/launch/online_async_launch.py'
        ]),
        launch_arguments={
            'slam_params_file': slam_params_path,
            'use_sim_time': 'true'
        }.items()
    )

    # 11. Navigation 2 (Planner, Controller, BT Navigator, etc.)
    nav2 = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(os.path.join(
            get_package_share_directory('dgbot_navigation'), 
            'launch', 
            'navigation.launch.py'
        )),
        launch_arguments={'use_sim_time': 'true'}.items()
    )

    # Retorno limpo e desduplicado da Árvore de Execução
    return LaunchDescription([
        gazebo,
        node_robot_state_publisher,
        spawn_entity,
        bridge,
        node_ekf,
        slam,
        nav2,
        #node_velocity_smoother,
        node_rviz
    ])