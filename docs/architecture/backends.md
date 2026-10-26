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
- `header.frame_id`: `base_footprint` (comando planar no frame do corpo);
- `twist.linear.x`: velocidade para frente/trás em m/s;
- `twist.linear.y`: velocidade lateral em m/s;
- `twist.angular.z`: velocidade de rotação em rad/s;
- demais componentes: zero.

O controlador transforma esse twist nas velocidades das quatro rodas, escreve
nas command interfaces `velocity`, lê as state interfaces `velocity` e calcula
`nav_msgs/msg/Odometry`. O parâmetro geométrico usado pelo controlador oficial
é `lx + ly`, e não dois parâmetros separados:

```text
lx = wheelbase / 2       = 0.226500 m
ly = meia bitola média   = 0.274051 m
lx + ly                  = 0.500551 m
raio da roda             = 0.047500 m
```

Esses valores foram atualizados na promoção do modelo CAD revisado em
18 de agosto de 2026. A pequena assimetria entre os quatro centros laterais é
preservada no URDF; como o controlador aceita um único escalar, ele usa a meia
bitola média.

## Perfis de backend

| Perfil | Plugin de hardware | O que valida | O que não valida |
|---|---|---|---|
| `mock` | `mock_components/GenericSystem` | carga do controller, interfaces, ordem/sinais das rodas, timeout e odometria em loopback | contato com o piso, massa, atrito ou movimento no Gazebo |
| `sim` | `gz_ros2_control/GazeboSimSystem` | juntas ligadas à física do Gazebo Harmonic, movimento e odometria simulados | dinâmica dos motores e segurança do AMR físico |
| ensaio sintético (não é perfil operacional) | protótipo C++ `dgbot_hardware/DgbotSystem` | lifecycle, protocolo, ACK, encoders e falhas em TCP loopback | não possui mapa nem destino físico liberado |
| `real` | adaptação industrial futura de `dgbot_hardware/DgbotSystem` | leitura/escrita industrial autorizada após os gates | permanece bloqueado; não herda ganhos ou limites de mock/fixture |

O perfil `mock` usa relógio do sistema e não inicia Gazebo. O perfil `sim` usa
`/clock` e `use_sim_time=true`. A leitura industrial da Sprint 12 pertence
ao perfil separado `commissioning`, sem `ros2_control` nem interfaces de
comando. Ela não libera `backend:=real`; o plugin de tração real pertence à
Sprint 13, depois dos gates físicos. O protótipo offline já existe, mas só
aceita o protocolo sintético e `127.0.0.1`; não libera `real`/`hybrid`.
Veja [Comunicação industrial](industrial.md#tração--protótipo-offline-da-sprint-13).

No perfil `sim`, `mecanum_contact:=true` troca a colisão cilíndrica neutra por
uma esfera com raio constante e atrito anisotrópico, seguindo o
[exemplo oficial do Gazebo Sim 8](https://github.com/gazebosim/gz-sim/blob/gz-sim8/examples/worlds/mecanum_drive.sdf).
`mu=1` atua na direção de tração e `mu2=0` permite o movimento ao longo do
eixo equivalente dos roletes. As direções diagonais são expressas em
`base_footprint`, não nos eixos da roda giratória. Visual Mecanum, quatro
juntas comandadas e massa de `0,4 kg` por roda permanecem inalterados.

Esse é um modelo de ordem reduzida para testes sistêmicos, não um simulador
de rolamentos, deformação da borracha ou contato individual de roletes.
Não usa teletransporte, pose imposta, nem o plugin nativo de drive; o movimento
continua sendo resolvido pela física a partir das juntas `ros2_control`.
O contato esférico também não reproduz a largura real dos flancos da roda:
serve aos ensaios em piso plano, não ao estudo de degraus/obstáculos. Na
Sprint 9, o footprint/costmap deve considerar o envelope de colisão do
Gazebo; para o AMR físico, medir o envelope mecânico real separadamente.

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

`mock_control.launch.py` e `sim_control.launch.py` expõem
`enable_odom_tf` com padrão `true`. O perfil `dgbot_localization` passa
`false` ao controlador e habilita `publish_tf` somente no EKF.

O `reference_timeout` do controlador é uma segunda barreira para perda do
processo de safety. Ele não substitui `dgbot_safety`, E-stop ou parada do CLP.

As diagonais de covariância de `odom/raw` são explícitas. X recebe maior
confiança que Y/yaw, enquanto Z/roll/pitch usam variância alta por não serem
observados pela odometria de rodas. A justificativa e o aceite quantitativo
estão em [`../validation/motion.md`](../validation/motion.md).
