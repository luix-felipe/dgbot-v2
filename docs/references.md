# Referencias ROS 2 Usadas no DGBOT

Este arquivo registra a documentacao ROS 2 e ecossistema ROS 2 usada ate aqui
no projeto DGBOT.

Objetivo:

- deixar claro de onde vieram as decisoes tecnicas;
- facilitar estudo e revisao futura;
- evitar depender apenas de memoria ou logs antigos;
- separar fonte oficial, arquivo local instalado e anotacao de projeto.

Data de consolidacao inicial: 2026-06-09. Índice interno revisado em
2026-07-18.

## Convencao

Tipos usados neste arquivo:

- `Oficial`: documentacao mantida pelo projeto ou pacote.
- `Local`: arquivo instalado no NUC em `/opt/ros/jazzy`.
- `Projeto`: documentacao criada dentro deste repositorio.
- `Apoio`: material usado como referencia complementar.

## Base ROS 2 Jazzy

| Tema | Fonte | Tipo | Onde usamos |
| --- | --- | --- | --- |
| Documentacao principal do ROS 2 Jazzy | <https://docs.ros.org/en/jazzy/index.html> | Oficial | Base geral da stack ROS 2 Jazzy. |
| Tutoriais ROS 2 Jazzy | <https://docs.ros.org/en/jazzy/Tutorials.html> | Oficial | Consulta geral para CLI, pacotes, launch, TF, URDF e RViz. |
| Configuracao de ambiente | <https://docs.ros.org/en/jazzy/Tutorials/Beginner-CLI-Tools/Configuring-ROS2-Environment.html> | Oficial | Uso de `source /opt/ros/jazzy/setup.bash` e `source install/setup.bash`. |
| Criacao de workspace | <https://docs.ros.org/en/jazzy/Tutorials/Beginner-Client-Libraries/Creating-A-Workspace/Creating-A-Workspace.html> | Oficial | Organizacao do workspace em `src/`, `build/`, `install/` e `log/`. |
| `colcon` | <https://docs.ros.org/en/jazzy/Tutorials/Beginner-Client-Libraries/Colcon-Tutorial.html> | Oficial | Builds com `colcon build --symlink-install --packages-select ...`. |
| Criacao de pacote ROS 2 | <https://docs.ros.org/en/jazzy/Tutorials/Beginner-Client-Libraries/Creating-Your-First-ROS2-Package.html> | Oficial | Estrutura de pacotes como `dgbot_sensors`, `dgbot_bringup` e `dgbot_navigation`. |
| Publicador/assinante Python | <https://docs.ros.org/en/jazzy/Tutorials/Beginner-Client-Libraries/Writing-A-Simple-Py-Publisher-And-Subscriber.html> | Oficial | Base conceitual do driver Python do LiDAR OLEI publicando `/scan`. |

## CLI ROS 2

| Tema | Fonte | Tipo | Onde usamos |
| --- | --- | --- | --- |
| Ferramentas CLI ROS 2 | <https://docs.ros.org/en/jazzy/Tutorials/Beginner-CLI-Tools.html> | Oficial | Comandos `ros2 topic`, `ros2 node`, `ros2 lifecycle`, `ros2 launch`, `ros2 run`. |
| Nos | <https://docs.ros.org/en/jazzy/Tutorials/Beginner-CLI-Tools/Understanding-ROS2-Nodes/Understanding-ROS2-Nodes.html> | Oficial | Diagnostico de `bt_navigator`, `controller_server`, `planner_server`, `ekf_node`. |
| Topicos | <https://docs.ros.org/en/jazzy/Tutorials/Beginner-CLI-Tools/Understanding-ROS2-Topics/Understanding-ROS2-Topics.html> | Oficial | Validacao de `/scan`, `/odom`, `/cmd_vel`, `/map`, topicos da RealSense. |
| Parametros | <https://docs.ros.org/en/jazzy/Tutorials/Beginner-CLI-Tools/Understanding-ROS2-Parameters/Understanding-ROS2-Parameters.html> | Oficial | Arquivos YAML de Nav2, SLAM Toolbox, EKF e sensores. |
| Actions | <https://docs.ros.org/en/jazzy/Tutorials/Beginner-CLI-Tools/Understanding-ROS2-Actions/Understanding-ROS2-Actions.html> | Oficial | Contexto de Nav2, `NavigateToPose` e servidores de acao. |

## Launch ROS 2

| Tema | Fonte | Tipo | Onde usamos |
| --- | --- | --- | --- |
| Launch em ROS 2 | <https://docs.ros.org/en/jazzy/Tutorials/Intermediate/Launch/Launch-Main.html> | Oficial | `sim.launch.py`, `real_sensors.launch.py`, launch do LiDAR e RealSense. |
| Launch em Python/XML/YAML | <https://docs.ros.org/en/jazzy/How-To-Guides/Launch-file-different-formats.html> | Oficial | Padrao adotado: launch files em Python. |
| Launch composable nodes | <https://docs.ros.org/en/jazzy/How-To-Guides/Launching-composable-nodes.html> | Oficial | Referencia futura para otimizar sensores/camera se necessario. |

## TF, URDF, Xacro e RViz

| Tema | Fonte | Tipo | Onde usamos |
| --- | --- | --- | --- |
| `tf2` | <https://docs.ros.org/en/jazzy/Tutorials/Intermediate/Tf2/Tf2-Main.html> | Oficial | Diagnostico com `tf2_echo`, arvore `map -> odom -> base_footprint -> laser_frame`. |
| `tf2_ros` | <https://docs.ros.org/en/jazzy/p/tf2_ros/> | Oficial | Ferramentas `tf2_echo` e integracao com `robot_state_publisher`. |
| URDF | <https://docs.ros.org/en/jazzy/Tutorials/Intermediate/URDF/URDF-Main.html> | Oficial | Estrutura do modelo em `dgbot_description/urdf`. |
| Xacro | <https://docs.ros.org/en/jazzy/Tutorials/Intermediate/URDF/Using-Xacro-to-Clean-Up-a-URDF-File.html> | Oficial | Modularizacao em `dgbot_level0.urdf.xacro`, `lidar.xacro`, `camera.xacro`. |
| URDF com `robot_state_publisher` | <https://docs.ros.org/en/jazzy/Tutorials/Intermediate/URDF/Using-URDF-with-Robot-State-Publisher-py.html> | Oficial | Publicacao de TF fixo/dinamico a partir do URDF. |
| `robot_state_publisher` | <https://docs.ros.org/en/ros2_packages/jazzy/api/robot_state_publisher/index.html> | Oficial | `robot_description`, `/tf`, `/tf_static` e `joint_states`. |
| RViz | <https://docs.ros.org/en/jazzy/Tutorials/Intermediate/RViz/RViz-Main.html> | Oficial | Visualizacao de RobotModel, LaserScan, PointCloud2, frames e camera. |

## Interfaces e Mensagens

| Tema | Fonte | Tipo | Onde usamos |
| --- | --- | --- | --- |
| `sensor_msgs` | <https://docs.ros.org/en/jazzy/p/sensor_msgs/> | Oficial | Base das mensagens de LiDAR, IMU, camera, joint states e point cloud. |
| `sensor_msgs/msg/LaserScan` | <https://docs.ros.org/en/jazzy/p/sensor_msgs/msg/LaserScan.html> | Oficial | Publicacao do LiDAR simulado e real em `/scan`. |
| `sensor_msgs/msg/PointCloud2` | <https://docs.ros.org/en/jazzy/p/sensor_msgs/msg/PointCloud2.html> | Oficial | Point cloud da RealSense e camera simulada. |
| `sensor_msgs/msg/Image` | <https://docs.ros.org/en/jazzy/p/sensor_msgs/msg/Image.html> | Oficial | RGB/depth da RealSense e camera simulada. |
| `sensor_msgs/msg/Imu` | <https://docs.ros.org/en/jazzy/p/sensor_msgs/msg/Imu.html> | Oficial | IMU simulada e futura IMU real. |
| `sensor_msgs/msg/JointState` | <https://docs.ros.org/en/jazzy/p/sensor_msgs/msg/JointState.html> | Oficial | Estados de juntas para `robot_state_publisher` e controle. |
| `geometry_msgs/msg/Twist` | <https://docs.ros.org/en/jazzy/p/geometry_msgs/msg/Twist.html> | Oficial | `/cmd_vel`, `/cmd_vel_nav`, comandos de velocidade da base. |
| `nav_msgs/msg/Odometry` | <https://docs.ros.org/en/jazzy/p/nav_msgs/msg/Odometry.html> | Oficial | `/odom`, `/odometry/filtered`, odometria para Nav2 e EKF. |

## Lifecycle

| Tema | Fonte | Tipo | Onde usamos |
| --- | --- | --- | --- |
| Lifecycle package | <https://docs.ros.org/en/jazzy/p/lifecycle/index.html> | Oficial | Entendimento de estados `unconfigured`, `inactive`, `active`. |
| `lifecycle_msgs` | <https://docs.ros.org/en/jazzy/p/lifecycle_msgs/> | Oficial | Servicos e mensagens usados por `ros2 lifecycle get`. |
| Design de lifecycle nodes | <https://design.ros2.org/articles/node_lifecycle.html> | Oficial | Modelo conceitual dos lifecycle nodes usados no Nav2. |

## Nav2

| Tema | Fonte | Tipo | Onde usamos |
| --- | --- | --- | --- |
| Nav2 Configuration Guide | <https://docs.nav2.org/configuration/index.html> | Oficial | Referencia geral de parametros de Nav2. |
| Behavior-Tree Navigator | <https://docs.nav2.org/configuration/packages/configuring-bt-navigator.html> | Oficial | Correcao do `bt_navigator` em Jazzy, sem duplicar plugins internos. |
| Docking Server | <https://docs.nav2.org/configuration/packages/configuring-docking-server.html> | Oficial | Adicao do bloco `docking_server` em `nav2_params.yaml`. |
| Docking Framework Jazzy API | <https://api.nav2.org/nav2-jazzy/html/md_nav2_docking_README.html> | Oficial | Contexto do `opennav_docking::SimpleChargingDock`. |
| Robot localization com Nav2 | <https://docs.nav2.org/setup_guides/odom/setup_robot_localization.html> | Oficial | Contexto do EKF publicando odometria para Nav2. |
| Parametros oficiais Nav2 Jazzy | `/opt/ros/jazzy/share/nav2_bringup/params/nav2_params.yaml` | Local | Comparativo para `bt_navigator`, `collision_monitor` e `docking_server`. |
| Launch oficial Nav2 Jazzy | `/opt/ros/jazzy/share/nav2_bringup/launch/navigation_launch.py` | Local | Confirmacao de que o Jazzy lanca `docking_server` no bringup. |
| Relatorio DGBOT Nav2 | `docs/troubleshooting/nav2_jazzy_bt_docking.md` | Projeto | Registro do problema e da correcao aplicada. |

## ros2_control e Mecanum

| Tema | Fonte | Tipo | Onde usamos |
| --- | --- | --- | --- |
| ros2_control Getting Started | <https://control.ros.org/jazzy/doc/getting_started/getting_started.html> | Oficial | Conceito de controller manager, hardware abstraction e controllers. |
| ros2_controllers | <https://control.ros.org/jazzy/doc/ros2_controllers/doc/controllers_index.html> | Oficial | Indice dos controllers usados/avaliados. |
| Mecanum Drive Controller | <https://control.ros.org/jazzy/doc/ros2_controllers/mecanum_drive_controller/doc/userdoc.html> | Oficial | Cinematica mecanum, entradas `Twist`, odometria e parametros de rodas. |
| CLI do ros2_control | <https://control.ros.org/jazzy/doc/ros2_control/ros2controlcli/doc/userdoc.html> | Oficial | Validacao futura com `ros2 control list_controllers` e interfaces. |

## SLAM e Localizacao

| Tema | Fonte | Tipo | Onde usamos |
| --- | --- | --- | --- |
| SLAM Toolbox Jazzy | <https://docs.ros.org/en/jazzy/p/slam_toolbox/> | Oficial | `online_async_launch.py`, `/map`, `map -> odom`, scan matching. |
| Config SLAM Toolbox online async | `/opt/ros/jazzy/share/slam_toolbox/config/mapper_params_online_async.yaml` | Local | Base para comparar `slam_params.yaml`. |
| Launch SLAM Toolbox online async | `/opt/ros/jazzy/share/slam_toolbox/launch/online_async_launch.py` | Local | Launch incluido no `sim.launch.py`. |
| robot_localization ROS Index | <https://index.ros.org/p/robot_localization/> | Oficial | Identificacao do pacote e versoes disponiveis. |
| robot_localization exemplos locais | `/opt/ros/jazzy/share/robot_localization/params/ekf.yaml` | Local | Base de parametros para EKF. |
| robot_localization exemplos locais | `/opt/ros/jazzy/share/robot_localization/params/ukf.yaml` | Local | Referencia futura, nao usada no DGBOT ainda. |

Observacao: a documentacao historica mais completa de `robot_localization`
continua apontando para paginas antigas e wiki/ROS 1 em muitos lugares. Para o
DGBOT, as decisoes praticas ate aqui vieram principalmente dos exemplos locais
do pacote Jazzy e do guia de odometria do Nav2.

## Gazebo via ROS 2

| Tema | Fonte | Tipo | Onde usamos |
| --- | --- | --- | --- |
| `ros_gz_bridge` Jazzy | <https://docs.ros.org/en/ros2_packages/jazzy/api/ros_gz_bridge/index.html> | Oficial | Bridge `/scan`, `/cmd_vel`, `/odom`, `/tf`, camera e IMU. |
| Launch local `ros_gz_bridge` | `/opt/ros/jazzy/share/ros_gz_bridge/launch/ros_gz_bridge.launch.py` | Local | Referencia do pacote instalado. |
| Tutorial Gazebo em ROS 2 | <https://docs.ros.org/en/jazzy/Tutorials/Advanced/Simulators/Gazebo/Simulation-Gazebo.html> | Oficial | Contexto geral de simulacao Gazebo em ROS 2. |

## RealSense

| Tema | Fonte | Tipo | Onde usamos |
| --- | --- | --- | --- |
| Repositorio RealSense ROS | <https://github.com/IntelRealSense/realsense-ros> | Oficial | Driver ROS 2 da RealSense D455. |
| Launch local RealSense | `/opt/ros/jazzy/share/realsense2_camera/launch/rs_launch.py` | Local | Incluido em `src/dgbot_sensors/launch/realsense_d455.launch.py`. |
| Config local RealSense | `/opt/ros/jazzy/share/realsense2_camera/config/global_settings.yaml` | Local | Referencia futura de parametros. |

## Documentacao Interna Que Usa Essas Fontes

| Arquivo | Assunto |
| --- | --- |
| `docs/architecture/overview.md` | Estrutura sim/real/hybrid e arquitetura dos pacotes. |
| `docs/architecture/amr_architecture_map.md` | Visão macro de pacotes, nós, tópicos e protocolos. |
| `docs/architecture/interface_contracts.md` | Contratos atuais, alvos e decisões abertas. |
| `docs/development/terminal_reference.md` | Comandos de teste e diagnóstico por nível de risco. |
| `docs/roadmap.md` | Gates vivos entre SITL, bancada e hardware real. |
| `docs/navigation/nav2_pause_report_2026-05-27.md` | Historico do gargalo Nav2 apos reorganizacao. |
| `docs/troubleshooting/nav2_jazzy_bt_docking.md` | Correcao do `bt_navigator` e `docking_server`. |
| `docs/troubleshooting/lidar_range_min_ogre2.md` | Diagnostico do LiDAR simulado e render engine. |
| `docs/sensors/olei_lr_1bs5h_driver.md` | Driver ROS 2 do LiDAR real OLEI. |
| `docs/commissioning/real_sensors_bringup.md` | Bringup de sensores reais sem Gazebo/Nav2. |
| `docs/validation/real_sensors_bench_visual.md` | Validacao visual de bancada no RViz. |

## Pendencias de Referencia

Ainda falta consolidar fora deste arquivo:

- manuais do hardware fisico: CLP/Modbus/CANopen, motores e drives;
- datasheet/manual do LiDAR OLEI com nome exato do PDF e paginas usadas;
- documentacao especifica do Gazebo Harmonic/SDF usada para mundos e sensores;
- documentacao de seguranca industrial quando a Sprint 10 iniciar.
