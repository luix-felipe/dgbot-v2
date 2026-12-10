# Modelo e Perfil de Sensores

## Separação de responsabilidades

```text
dgbot_description   geometria, massas e árvore de frames neutra
        ↓
dgbot_hardware      rodas e única autoridade ros2_control/Gazebo
        ↓
dgbot_sensors       sensores Gazebo, mundo de ensaio e bridges GZ_TO_ROS
```

`dgbot_sensors` inclui `dgbot_sim.urdf.xacro`; ele não cria outro controller
manager, plugin Mecanum ou fonte de odometria. Essa direção de dependência
permite que a descrição continue utilizável no RViz e que o backend de rodas
continue testável sem renderização.

## Modelo

- `lidar_mount_link` representa a carcaça na pose extraída do CAD promovido;
- `laser_frame` fornece X para frente, Y para esquerda e Z para cima;
- `imu_link` permanece no centro provisório de `base_link` até a escolha e
  medição do IMU físico;
- a câmera possui `camera_link`, frames de cor/profundidade e os dois frames
  ópticos; cor e profundidade são coincidentes somente no baseline simulado.

Os sensores são acrescentados por `dgbot_gazebo_sensors.xacro`. O mundo
`sensor_world.sdf` carrega explicitamente os sistemas `Sensors` e `Imu` do
Gazebo e contém um alvo conhecido à frente do AMR.

O perfil integrado `factory_sim.launch.py` seleciona o mundo
`factory_floor.sdf`, inclui `sim_sensors.launch.py` e inicia uma única instância
do RViz. Assim, Gazebo continua sendo a fonte da física e sensores, o backend
de rodas continua sendo a única autoridade de controle/odometria e o RViz é
somente consumidor. O robô nasce na área livre em `x=4.0`, `y=0.0`, com yaw
igual a π.

## Bridges

O arquivo `sim_bridge.yaml` declara seis caminhos somente Gazebo → ROS:

| Gazebo | ROS 2 | Tipo ROS |
|---|---|---|
| `/scan` | `/scan` | `LaserScan` |
| `/imu/data` | `/imu/data` | `Imu` |
| `/camera/image` | `/camera/color/image_raw` | `Image` |
| `/camera/camera_info` | `/camera/color/camera_info` | `CameraInfo` |
| `/camera/depth_image` | `/camera/depth/image_rect_raw` | `Image` |
| `/camera/points` | `/camera/depth/points_raw` | `PointCloud2` |

Todos usam `SENSOR_DATA`. O tópico `_raw` é uma interface interna: o nó C++
`rgbd_point_cloud_corrector` aplica a rotação
`(x, y, z) → (-y, -z, x)` e publica `/camera/depth/points` no frame
`camera_color_optical_frame`. Isso corrige a divergência do RGB-D do Gazebo
Harmonic, que altera o `frame_id` para óptico sem converter os valores nativos
da nuvem. `/clock` pertence ao launch de simulação, e `/joint_states`,
`/cmd_vel/safe`, `/odom/raw` e `/tf` pertencem ao backend de rodas.

## Execução e inspeção

O procedimento completo de aceite está em
[Testes e validação do modelo, rodas e sensores](../validation/model-sensors.md).

Da raiz do workspace, compile e escolha **um** perfil. O integrado inclui
supervisão e safety:

```bash
make build
make sim GUI=false HEADLESS=true RVIZ=false
```

Como alternativa para ensaios de domínio, após carregar o ambiente, use
`ros2 launch dgbot_sensors sim_sensors.launch.py headless:=true gui:=false`
ou `ros2 launch dgbot_sensors factory_sim.launch.py`; não os inicie em paralelo
com outro perfil. Em um segundo terminal, inspecione o perfil em execução:

```bash
source /opt/ros/jazzy/setup.bash
source install/setup.bash
ros2 topic list -t
ros2 topic hz /scan
ros2 topic echo --once /imu/data --field header
```

O launch aceita carga útil, substituição de modelo, mundo, pose inicial, GUI e
estado pausado. `payload_mass` atravessa sensores e hardware até a expansão do
Xacro oficial. O bringup integrado da Sprint 11 reutiliza esse perfil sem
copiar sua orquestração.

`enable_odom_tf` também é encaminhado ao backend. Seu padrão permanece `true`;
o perfil de localização o define como `false` para transferir a autoridade de
`odom -> base_footprint` ao EKF.

No NUC de desenvolvimento, o aceite headless usa ±10% da taxa configurada para
LiDAR, IMU, RGB e `camera_info`, `25–33 Hz` para depth/points e latência P95
máxima de `50 ms` contra `/clock`.

## Limites

Os valores simulados são baseline recuperado e reproduzível. A câmera RGB-D do
Gazebo possui um único frame público de saída; por isso todos os seus streams
simulados usam `camera_color_optical_frame`. A correção é específica do fluxo
simulado e não deve ser colocada após o futuro driver físico, que já deverá
publicar no padrão óptico. Drivers, calibração, covariâncias e
diagnóstico/recuperação específicos dos sensores físicos permanecem no plano
da Sprint 14, sem implementação ou aceite físico nesta base.

Durante o spawn, `sdformat` avisa que `gz_frame_id` não pertence ao schema SDF;
essa é uma extensão consumida pelo Gazebo e os frames foram confirmados nas
mensagens ROS. `gz_ros2_control` também informa que ignorou a IMU por ela não
estar em `hardware_info`: isso é intencional, pois o IMU é autoridade do sistema
de sensores + bridge, não uma interface do controlador das rodas.

## Sensores físicos e instrumentação offline — Sprint 14

O [plano da Sprint 14](../sprints.md#sprint-14--sensores-físicos), estudado em
28/10/2026, prevê uma bancada `real_sensors` sem tração, separada da simulação
e dos perfis de movimento. Drivers e operação física ainda não estão implementados.

O responsável informou OLEI LR-1BS5H e RealSense D455, com detalhes a confirmar.
O [inventário de 14A](../validation/sensors-inventory.yaml) mantém explícitas as
pendências. A entrega parcial de 14B acrescenta monitor C++, preflight e replay
**exclusivamente sintéticos**, descritos na
[validação de sensores](../validation/sensors.md). A entrada `real_sensors`
recusa execução antes de iniciar nós; não existe fallback para a fixture.

`olei_packet` decodifica em memória o formato de referência OLEI v2.0. A
biblioteca separa a leitura de bytes da futura montagem do `LaserScan` e do
relógio ROS. Seu aceite usa datagramas sintéticos.
[Parser offline](../validation/sensors.md#parser-offline-do-lidar-olei).

Confirmar documentação/versões/perfis das unidades e avaliar a IMU integrada da D455.
A proposta de TF físico deixa montagem no chassi com o URDF e extrínsecas
internas calibradas da câmera com o driver, sem duplicação. O frame nativo
da IMU física pode diferir de `imu_link`; isso exige revisão contratual,
não apenas mudança de header. Essas propostas não alteram a árvore simulada
ou os contratos aprovados atuais durante o planejamento.

`rgbd_point_cloud_corrector`, parâmetros de câmera coincidentes e tolerâncias
de latência do Gazebo não serão reaproveitados automaticamente no hardware.
Critérios físicos, calibração e evidências devem seguir os gates do plano e
as [referências estudadas](../references.md#estudo-direcionado-à-sprint-14).
