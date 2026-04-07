node_ros_gz_bridge = Node(
        package='ros_gz_bridge',
        executable='parameter_bridge',
        name='ros_gz_bridge',
        arguments=[
            # 1. Comando de Velocidade (ROS -> Gazebo)
            '/cmd_vel@geometry_msgs/msg/Twist]gz.msgs.Twist',

            # 2. Odometria (Gazebo -> ROS)
            '/odom@nav_msgs/msg/Odometry[gz.msgs.Odometry',

            # 3. Estado das Juntas (Gazebo -> ROS)
            '/joint_states@sensor_msgs/msg/JointState[gz.msgs.Model',

            # 4. Relógio da Simulação (Sincronia de TF)
            '/clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock',

            # 5. SPRINT 2: Nuvem de Pontos do SICK TiM571 (Gazebo -> ROS)
            '/scan@sensor_msgs/msg/LaserScan[gz.msgs.LaserScan'
        ],
        output='screen'
    )
