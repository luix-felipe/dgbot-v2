import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch_ros.actions import Node
import xacro

def generate_launch_description():
    pkg_path = get_package_share_directory('dgbot_description')
    
    # Processamento da Cinemática
    xacro_file = os.path.join(pkg_path, 'urdf', 'dgbot_level0.urdf.xacro')
    robot_description_raw = xacro.process_file(xacro_file).toxml()
    
    rviz_config_path = os.path.join(pkg_path, 'rviz', 'base_link.rviz')
    controller_params_file = os.path.join(
        get_package_share_directory('dgbot_bringup'),
        'config',
        'sim',
        'controllers.yaml'
    )

    # NÓ 1: Publicador de Estado da Árvore TF
    node_robot_state_publisher = Node(
        package='robot_state_publisher',
        executable='robot_state_publisher',
        output='screen',
        parameters=[{'robot_description': robot_description_raw}]
    )

    # NÓ 2: RViz2 (Visualizador)
    node_rviz = Node(
        package='rviz2',
        executable='rviz2',
        name='rviz2',
        output='screen',
        arguments=['-d', rviz_config_path]
    )

    # NÓ 3: O Gerenciador de Controladores (Cérebro)
    node_controller_manager = Node(
        package='controller_manager',
        executable='ros2_control_node',
        parameters=[{'robot_description': robot_description_raw}, controller_params_file],
        output='screen'
    )

    # NÓ 4: Instanciador do Leitor de Encoders
    spawn_jsb = Node(
        package='controller_manager',
        executable='spawner',
        arguments=['joint_state_broadcaster', '--controller-manager', '/controller_manager'],
        output='screen',
    )

    # NÓ 5: Instanciador do Controlador Mecanum
    spawn_mecanum = Node(
        package='controller_manager',
        executable='spawner',
        arguments=['dgbot_base_controller', '--controller-manager', '/controller_manager'],
        output='screen',
    )

    # NÓ 6: Tradutor de Segurança Temporal (Twist Stamper)
    # Converte os comandos legados do teclado para o padrão industrial do Jazzy
    node_twist_stamper = Node(
        package='twist_stamper',
        executable='twist_stamper',
        name='twist_stamper',
        remappings=[
            ('cmd_vel_in', '/cmd_vel'),
            ('cmd_vel_out', '/dgbot_base_controller/reference')
        ]
    )

    return LaunchDescription([
        node_robot_state_publisher,
        node_rviz,
        node_controller_manager,
        spawn_jsb,
        spawn_mecanum,
        node_twist_stamper
    ])
