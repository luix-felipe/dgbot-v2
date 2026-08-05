# Backends de Movimento e Controlador Mecanum

Este documento distingue a API de movimento, o controlador cinemático e o
backend que aplica comandos às juntas. A seleção é feita pelo bringup; nunca há
mais de um backend carregado para as mesmas quatro juntas.

## Cadeia comum

```text
cmd_vel/safe  [geometry_msgs/msg/TwistStamped]
       │ remap explícito
       ▼
mecanum_drive_controller/reference
       │ cinemática inversa
       ▼
{front,rear}_{left,right}_wheel_joint/velocity
       │
       ▼
backend selecionado: mock | sim | real
       │ estados de velocidade das juntas
       ▼
mecanum_drive_controller/odometry ──remap──> odom/raw
```

`mecanum_drive_controller` é uma instância do plugin
`mecanum_drive_controller/MecanumDriveController`, carregada dentro do
`controller_manager`. Ela expõe interfaces ROS como um nó gerenciado pelo
`ros2_control`, mas não é um driver de motor e não acessa diretamente Gazebo,
CLP ou CANopen.

O comando é `geometry_msgs/msg/TwistStamped`:

- `header.stamp`: instante de validade do comando;
- `header.frame_id`: `base_link`;
- `twist.linear.x`: velocidade para frente/trás em m/s;
- `twist.linear.y`: velocidade lateral em m/s;
- `twist.angular.z`: velocidade de rotação em rad/s;
- demais componentes: zero.

O controlador transforma esse twist nas velocidades das quatro rodas, escreve
nas command interfaces `velocity`, lê as state interfaces `velocity` e calcula
`nav_msgs/msg/Odometry`. O parâmetro geométrico usado pelo controlador oficial
é `lx + ly`, e não dois parâmetros separados:

```text
lx = wheelbase / 2 = 0.22650 m
ly = bitola / 2    = 0.27406 m
lx + ly            = 0.50056 m
raio da roda       = 0.04800 m
```

## Perfis de backend

| Perfil | Plugin de hardware | O que valida | O que não valida |
|---|---|---|---|
| `mock` | `mock_components/GenericSystem` | carga do controller, interfaces, ordem/sinais das rodas, timeout e odometria em loopback | contato com o piso, massa, atrito ou movimento no Gazebo |
| `sim` | `gz_ros2_control/GazeboSimSystem` | juntas ligadas à física do Gazebo Harmonic, movimento e odometria simulados | dinâmica dos motores e segurança do AMR físico |
| `real` | futuro plugin C++ `dgbot_hardware/DgbotSystem` | leitura/escrita industrial autorizada após os gates | não pode herdar ganhos ou limites do mock sem calibração |

O perfil `mock` usa relógio do sistema e não inicia Gazebo. O perfil `sim` usa
`/clock` e `use_sim_time=true`. O perfil `real` começa somente leitura e não
habilita torque até cumprir os gates de commissioning.

O plugin nativo `gz::sim::systems::MecanumDrive` não será carregado junto com
`gz_ros2_control`: ambos poderiam comandar as mesmas juntas e publicar
odometria concorrente. A opção inicial do DGBOT é reutilizar o controlador
oficial do `ros2_control` nos perfis `mock` e `sim`.

## Tópicos e autoridades

O bringup declara os seguintes remaps, sem alterar a API externa do DGBOT:

| Interface do controlador | API DGBOT | Regra |
|---|---|---|
| `mecanum_drive_controller/reference` | `cmd_vel/safe` | única entrada externa do controlador |
| `mecanum_drive_controller/odometry` | `odom/raw` | odometria de rodas sem EKF |
| `mecanum_drive_controller/tf_odometry` | `/tf` | somente até o EKF assumir `odom -> base_footprint`; pode ser desabilitada por perfil |

O `reference_timeout` do controlador é uma segunda barreira para perda do
processo de safety. Ele não substitui `dgbot_safety`, E-stop ou parada do CLP.

