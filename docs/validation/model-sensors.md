# Testes e Validação do Modelo, Rodas e Sensores

## Objetivo

Este procedimento valida o baseline de software construído até a Sprint 6:

- descrição URDF/XACRO e árvore TF;
- malhas, colisões, massas e inércias;
- interfaces das quatro rodas e controlador Mecanum;
- backends `mock` e Gazebo;
- LiDAR, IMU e câmera RGB-D simulados;
- bridges Gazebo → ROS 2;
- composição sem autoridades duplicadas.

O procedimento não aprova tração ou sensores físicos. O contato Mecanum e as
covariâncias dos backends de software são validados separadamente em
[`motion.md`](motion.md); extrínsecas físicas, drives, encoders, E-stop e
segurança ainda exigem validação própria.

## Regras antes de iniciar

1. Execute somente um launch de perfil por vez.
2. `sim_sensors.launch.py` já inclui `sim_control.launch.py`.
3. `factory_sim.launch.py` já inclui `sim_sensors.launch.py`.
4. Não abra esses perfis simultaneamente.
5. Não publique comandos de movimento durante este ensaio estrutural.
6. Encerre cada perfil com `Ctrl+C` antes de iniciar o próximo.

## Preparação do terminal

Abra um terminal e confira o workspace:

```bash
cd /home/dgbot/dgbot-v2
pwd
colcon list
```

Resultado esperado de `colcon list`:

```text
dgbot_description  src/robot/description
dgbot_hardware     src/robot/hardware
dgbot_sensors      src/robot/sensors
```

Compile usando o alias configurado:

```bash
build
```

O alias executa `colcon build --symlink-install` e carrega
`install/setup.bash`. Em um terminal sem os aliases, use:

```bash
cd /home/dgbot/dgbot-v2
source /opt/ros/jazzy/setup.bash
colcon build --symlink-install
source install/setup.bash
```

## Catálogo de launches

| Perfil | Caminho no código-fonte | Comando | Escopo |
|---|---|---|---|
| Inspeção | `src/robot/description/launch/view_model.launch.py` | `ros2 launch dgbot_description view_model.launch.py` | URDF, TF e RViz; sem Gazebo |
| Simulação mínima | `src/robot/description/launch/simulation.launch.py` | `ros2 launch dgbot_description simulation.launch.py` | modelo parado, Gazebo e `/clock`; sem controle/sensores |
| Rodas mock | `src/robot/hardware/launch/mock_control.launch.py` | `ros2 launch dgbot_hardware mock_control.launch.py` | interfaces e controladores sem física |
| Rodas no Gazebo | `src/robot/hardware/launch/sim_control.launch.py` | `ros2 launch dgbot_hardware sim_control.launch.py` | rodas, física e odometria; sem sensores |
| Aceite de movimento | `src/robot/hardware/launch/validate_motion.launch.py` | `ros2 launch dgbot_hardware validate_motion.launch.py backend:=sim` | sequência automática Mecanum e ground truth |
| Modelo completo | `src/robot/sensors/launch/sim_sensors.launch.py` | `ros2 launch dgbot_sensors sim_sensors.launch.py` | rodas, Gazebo, LiDAR, IMU e RGB-D |
| Fábrica integrada | `src/robot/sensors/launch/factory_sim.launch.py` | `ros2 launch dgbot_sensors factory_sim.launch.py` | modelo completo no chão de fábrica, Gazebo e RViz |

Depois do build, os launches ficam disponíveis também em:

```text
install/dgbot_description/share/dgbot_description/launch/
install/dgbot_hardware/share/dgbot_hardware/launch/
install/dgbot_sensors/share/dgbot_sensors/launch/
```

O caminho instalado de qualquer pacote pode ser consultado sem decorar o
prefixo:

```bash
ros2 pkg prefix --share dgbot_description
ros2 pkg prefix --share dgbot_hardware
ros2 pkg prefix --share dgbot_sensors
```

## 1. Testes automatizados

Execute toda a suíte:

```bash
dgbot-test
```

Sem o alias:

```bash
cd /home/dgbot/dgbot-v2
source /opt/ros/jazzy/setup.bash
source install/setup.bash
colcon test --event-handlers console_direct+
colcon test-result --verbose
```

Critério de aprovação:

```text
0 errors
0 failures
0 skipped
```

Os 69 testes atuais cobrem:

- expansão e aceitação do URDF;
- árvore, juntas, limites, malhas, colisões, massas e inércias;
- separação entre descrição neutra e plugins;
- perfis `mock` e `sim` com as mesmas quatro interfaces;
- configuração e launch dos controladores;
- presença exclusiva de LiDAR, IMU e RGB-D;
- parâmetros herdados de resolução, alcance, FOV e taxa;
- seis bridges unidirecionais com QoS `SENSOR_DATA`;
- conversão da nuvem RGB-D nativa para os eixos ópticos do ROS;
- mundo com os sistemas Gazebo necessários;
- ausência do plugin nativo Mecanum duplicado.

### Validação direta dos arquivos

```bash
xacro src/robot/sensors/urdf/dgbot_sim_sensors.urdf.xacro \
  > /tmp/dgbot_sim_sensors.urdf
check_urdf /tmp/dgbot_sim_sensors.urdf
gz sdf -k src/robot/sensors/worlds/sensor_world.sdf
gz sdf -k /tmp/dgbot_sim_sensors.urdf
```

Resultados esperados:

- `check_urdf`: `Successfully Parsed XML`;
- cada `gz sdf -k`: `Valid.`;
- raiz da árvore: `base_footprint`;
- `lidar_mount_link → laser_frame` presente;
- frames ópticos de cor e profundidade presentes.

O aviso de schema sobre `gz_frame_id` é conhecido. A tag é uma extensão usada
pelo Gazebo, e seu efeito deve ser confirmado nos headers ROS conforme a seção
de runtime.

## 2. Inspeção da descrição

Com RViz e interface das juntas:

```bash
ros2 launch dgbot_description view_model.launch.py
```

Sem interfaces gráficas:

```bash
ros2 launch dgbot_description view_model.launch.py \
  launch_rviz:=false \
  use_joint_state_publisher_gui:=false
```

Em outro terminal, carregue o workspace e inspecione TF:

```bash
cd /home/dgbot/dgbot-v2
source /opt/ros/jazzy/setup.bash
source install/setup.bash
ros2 run tf2_ros tf2_echo base_link laser_frame
```

Resultado esperado para `base_link → laser_frame`:

```text
Translation: [0.276, 0.000, 0.720]
Rotation RPY: [0.000, 0.000, 0.000]
```

A carcaça continua invertida em `lidar_mount_link`, mas o frame dos dados é
canônico: X para frente, Y para esquerda e Z para cima.

## 3. Validação isolada do backend mock

Terminal 1:

```bash
ros2 launch dgbot_hardware mock_control.launch.py
```

Terminal 2:

```bash
cd /home/dgbot/dgbot-v2
source /opt/ros/jazzy/setup.bash
source install/setup.bash
ros2 control list_controllers
ros2 control list_hardware_components
ros2 control list_hardware_interfaces
ros2 topic echo /joint_states --once
ros2 topic echo /odom/raw --once
```

Resultado esperado:

```text
joint_state_broadcaster    active
mecanum_drive_controller  active
```

As quatro interfaces `velocity` de comando devem aparecer como `claimed`. O
mock valida contratos e loopback, mas não comprova atrito, contato ou distância
percorrida.

## 4. Validação do modelo completo

Para a validação visual integrada, abra Gazebo e RViz com um único comando:

```bash
ros2 launch dgbot_sensors factory_sim.launch.py
```

O robô nasce em `x=4.0`, `y=0.0`, `yaw=π`, numa área livre do lado leste. O
Gazebo exibe a fábrica e o RViz abre com `odom` como frame fixo, modelo do
robô, TF, `/scan`, `/camera/depth/points`, `/camera/color/image_raw` e
`/odom/raw`. Para um ensaio sem janelas, mas com exatamente a mesma composição:

```bash
ros2 launch dgbot_sensors factory_sim.launch.py \
  gui:=false headless:=true launch_rviz:=false
```

Os argumentos `launch_rviz` e `rviz_config` controlam a visualização. Os
argumentos de modelo, mundo, pose e Gazebo são encaminhados ao perfil completo
já existente.

O perfil recomendado para o aceite atual é:

```bash
ros2 launch dgbot_sensors sim_sensors.launch.py \
  headless:=true \
  gui:=false
```

Para inspeção visual no Gazebo:

```bash
ros2 launch dgbot_sensors sim_sensors.launch.py
```

O launch aceita ainda:

```text
model, world, world_name, gui, headless, paused,
x, y, z, roll, pitch, yaw
```

Exemplo iniciando o robô em outra pose:

```bash
ros2 launch dgbot_sensors sim_sensors.launch.py \
  headless:=true gui:=false \
  x:=1.0 y:=0.5 yaw:=1.5708
```

### Nós e controladores

Em outro terminal:

```bash
cd /home/dgbot/dgbot-v2
source /opt/ros/jazzy/setup.bash
source install/setup.bash
ros2 node list
ros2 control list_controllers
```

Nós essenciais esperados:

```text
/clock_bridge
/controller_manager
/gz_ros_control
/joint_state_broadcaster
/mecanum_drive_controller
/rgbd_point_cloud_corrector
/robot_state_publisher
/sensor_bridge
```

Os dois controladores devem estar `active`.

### Tópicos e tipos

```bash
ros2 topic list -t
```

Interfaces essenciais:

| Tópico | Tipo | Frame esperado | Taxa de aceite |
|---|---|---|---|
| `/scan` | `sensor_msgs/msg/LaserScan` | `laser_frame` | 13,5–16,5 Hz |
| `/imu/data` | `sensor_msgs/msg/Imu` | `imu_link` | 45–55 Hz |
| `/camera/color/image_raw` | `sensor_msgs/msg/Image` | `camera_color_optical_frame` | 27–33 Hz |
| `/camera/color/camera_info` | `sensor_msgs/msg/CameraInfo` | `camera_color_optical_frame` | 27–33 Hz |
| `/camera/depth/image_rect_raw` | `sensor_msgs/msg/Image` | `camera_color_optical_frame` | 25–33 Hz no NUC |
| `/camera/depth/points` | `sensor_msgs/msg/PointCloud2` | `camera_color_optical_frame` | 25–33 Hz no NUC |
| `/joint_states` | `sensor_msgs/msg/JointState` | juntas do URDF | presença; taxa será aceita na Sprint 5 |
| `/odom/raw` | `nav_msgs/msg/Odometry` | `odom → base_footprint` | presença; taxa será aceita na Sprint 5 |

A câmera RGB-D simulada possui uma única origem de dados; por isso cor,
profundidade e nuvem usam o mesmo frame óptico neste perfil.
`/camera/depth/points_raw` é uma interface interna do simulador e não faz parte
do contrato para RViz, Nav2 ou percepção.

### Contagem de publishers

Execute para cada sensor:

```bash
ros2 topic info /scan
ros2 topic info /imu/data
ros2 topic info /camera/color/image_raw
ros2 topic info /camera/color/camera_info
ros2 topic info /camera/depth/image_rect_raw
ros2 topic info /camera/depth/points
```

Critério: `Publisher count: 1` em todos. Mais de um publisher indica launches
duplicados e reprova o ensaio.

### Headers, frames e timestamps

```bash
ros2 topic echo --once /scan --field header
ros2 topic echo --once /imu/data --field header
ros2 topic echo --once /camera/color/image_raw --field header
ros2 topic echo --once /camera/color/camera_info --field header
ros2 topic echo --once /camera/depth/image_rect_raw --field header
ros2 topic echo --once /camera/depth/points --field header
```

Critérios:

- `stamp.sec` ou `stamp.nanosec` não pode permanecer zero;
- o tempo deve avançar junto com `/clock`;
- todos os `frame_id` devem existir na árvore TF;
- frames devem corresponder à tabela anterior.

### Frequência

Meça um tópico de cada vez por alguns segundos e encerre com `Ctrl+C`:

```bash
ros2 topic hz /scan --window 30
ros2 topic hz /imu/data --window 30
ros2 topic hz /camera/color/image_raw --window 30
ros2 topic hz /camera/color/camera_info --window 30
ros2 topic hz /camera/depth/image_rect_raw --window 30
ros2 topic hz /camera/depth/points --window 30
```

Use a tabela de taxas como critério. O primeiro aviso de tópico ainda não
descoberto pode ocorrer durante a descoberta DDS; a medição só é válida depois
que a janela já recebeu mensagens.

### Conteúdo dos sensores

LiDAR:

```bash
ros2 topic echo --once /scan --field range_min
ros2 topic echo --once /scan --field range_max
```

Valores esperados:

```text
range_min ≈ 0.05 m
range_max = 25.0 m
819 amostras por mensagem
alvo central do mundo de teste ≈ 1.60 m
```

IMU parada:

```bash
ros2 topic echo --once /imu/data --field linear_acceleration
ros2 topic echo --once /imu/data --field angular_velocity
```

Resultado esperado: aceleração Z próxima de `9.80665 m/s²` e velocidades
angulares próximas de zero.

Informações da câmera:

```bash
ros2 topic echo --once /camera/color/camera_info
ros2 topic echo --once /camera/color/image_raw --field encoding
ros2 topic echo --once /camera/depth/image_rect_raw --field encoding
ros2 topic echo --once /camera/depth/points --field fields
```

Resultados esperados:

```text
resolução: 640 × 480
cor: rgb8
profundidade: 32FC1
nuvem: x, y, z, rgb
```

Evite executar `ros2 topic echo` na imagem completa sem `--field`, pois isso
imprime centenas de milhares de bytes no terminal.

### Gazebo Transport

Confirme que as fontes existem antes do bridge:

```bash
gz topic -l | sort
```

Tópicos Gazebo esperados:

```text
/scan
/scan/points
/imu/data
/camera/image
/camera/camera_info
/camera/depth_image
/camera/points
```

## 5. Encerramento e limpeza

No terminal do launch, pressione:

```text
Ctrl+C
```

O `parameter_bridge`, o bridge de relógio e o `robot_state_publisher` devem
informar encerramento limpo. O Gazebo pode aparecer com código `-2`, que
representa o `SIGINT` enviado pelo `Ctrl+C`.

Confirme que não restaram processos:

```bash
pgrep -af '[g]z sim|[r]obot_state_publisher|[p]arameter_bridge|[c]ontroller_manager'
```

Nenhum processo real desses componentes deve ser listado.

## Avisos conhecidos

| Mensagem | Interpretação | Ação |
|---|---|---|
| `gz_frame_id ... not defined in SDF` | extensão do Gazebo fora do schema SDF puro | aceitar somente se headers tiverem os frames corretos |
| `IMU sensor ... not found in hardware_info, skipping` | `gz_ros2_control` não é autoridade da IMU | esperado; a IMU pertence ao sistema Sensors + bridge |
| `Desired controller update period ... slower than simulation period` | controle em 100 Hz e física em 1 kHz | esperado no baseline |
| `topic ... does not appear to be published yet` no início | descoberta DDS ainda em curso | aguardar mensagens antes de medir |
| `Publisher count` maior que 1 | launch ou bridge duplicado | encerrar todos os perfis e iniciar somente um |

O executável `bridge_node` apresentou `SIGSEGV` no encerramento durante o
desenvolvimento. O launch final usa `parameter_bridge`; uma nova ocorrência de
`bridge_node` indica instalação antiga ou terminal que não carregou o build
atual.

## Resultado de referência — 10 de agosto de 2026

| Item | Resultado observado |
|---|---|
| Build | 3 pacotes concluídos |
| Testes | 44; 0 erros, 0 falhas, 0 skips |
| URDF/SDF | válidos |
| Controladores | 2 ativos |
| Publishers | 1 por stream de sensor |
| LiDAR | 15,0 Hz; 819 amostras; alvo a 1,60–1,62 m |
| IMU | 49,9 Hz; Z ≈ 9,80665 m/s² parada |
| RGB/info | aproximadamente 30,2 Hz |
| Depth/points | 25,9–28,5 Hz |
| Latência P95 contra `/clock` | 1–34 ms; limite 50 ms |
| Malhas | cinco recursos carregados sem erro |
| Encerramento do sensor bridge | limpo |

## Resultado da integração de fábrica — 13 de agosto de 2026

| Item | Resultado observado |
|---|---|
| Build | 3 pacotes concluídos |
| Testes | 49; 0 erros, 0 falhas, 0 skips |
| Mundo `factory_floor` | SDF válido; sistemas Physics, UserCommands, SceneBroadcaster, Sensors e Imu |
| Interfaces gráficas | Gazebo Sim 8.11.0 e RViz iniciados pelo mesmo launch |
| Controladores | `joint_state_broadcaster` e `mecanum_drive_controller` ativos |
| LiDAR no RViz | publisher e subscriber `BEST_EFFORT`; frame `laser_frame` |
| PointCloud2 no RViz | publisher e subscriber `BEST_EFFORT`; frame `camera_color_optical_frame` |
| Encerramento | RViz, bridges e `robot_state_publisher` encerrados limpidamente com `Ctrl+C` |

## Promoção do modelo CAD — 18 de agosto de 2026

O modelo CAD revisado substituiu o baseline anterior em
`dgbot_description/urdf/dgbot.urdf.xacro`. Após este ensaio, o arquivo
anterior, suas malhas e os launches provisórios foram removidos; somente o
modelo canônico participa dos launches padrão.

O ensaio integrado usou:

```bash
ros2 launch dgbot_sensors factory_sim.launch.py \
  payload_mass:=20.0 headless:=true gui:=false launch_rviz:=false
```

| Item | Resultado observado |
|---|---|
| Build | 3 pacotes concluídos |
| Testes | 62; 0 erros, 0 falhas, 0 skips |
| Modelo integrado carregado | 23 links com a carga opcional |
| Massa dinâmica | `70,322 kg`: modelo completo `50,322 kg` + carga `20,000 kg` |
| Autoridades | 1 sistema `ros2_control`, 1 plugin Gazebo de controle e 1 bridge de sensores |
| Controladores | `joint_state_broadcaster` e `mecanum_drive_controller` ativos |
| Juntas | quatro rodas presentes em `/joint_states` |
| Odometria | `/odom/raw`, frame `odom` |
| LiDAR | `/scan`, frame `laser_frame` |
| IMU | `/imu/data`, frame `imu_link` |
| Câmera | `camera_info` no frame `camera_color_optical_frame`; RGB, depth e points anunciados |
| Repouso inicial | pose `(4, 0, 0)`, nivelada, com yaw inicial `π` |
| Movimento de integração | `0,05 m/s` acionou as quatro rodas a aproximadamente `1,05263 rad/s` e alterou a pose física |
| Parada explícita | comando zero levou as quatro velocidades a aproximadamente zero |

O ensaio de movimento foi apenas um smoke test de integração, não o aceite da
Sprint 5. Um comando publicado pelo CLI com `stamp: now` usou o relógio do
sistema, enquanto o controlador usava `/clock`; esse timestamp futuro impediu
o timeout de referência. O zero foi enviado explicitamente e parou as rodas.
Os testes automáticos de movimento devem gerar timestamps no mesmo relógio do
nó com `use_sim_time=true`; misturar relógio do sistema e tempo simulado é
proibido pelo contrato.

## Correção dos eixos da câmera RGB-D — 18 de agosto de 2026

O RGB-D do Gazebo Harmonic publicava `frame_id` óptico, porém mantinha os
valores da nuvem em eixos nativos do Gazebo. Em RViz, isso fazia uma câmera
voltada para o norte produzir pontos voltados para leste. O problema também é
registrado no repositório oficial do
[Gazebo Sensors](https://github.com/gazebosim/gz-sensors/issues/29).

A ponte passou a publicar somente a interface interna
`/camera/depth/points_raw`. O executável C++
`rgbd_point_cloud_corrector` converte cada ponto pela relação
`(x, y, z) → (-y, -z, x)` e entrega `/camera/depth/points` no frame
`camera_color_optical_frame`.

| Medição | Nuvem bruta | Nuvem pública corrigida |
|---|---:|---:|
| Eixo de profundidade | mediana `X = 1,569 m` | mediana `Z = 1,568 m` |
| Percentil 5 da profundidade | `X = 0,829 m` | `Z = 0,829 m` |
| Percentil 95 da profundidade | `X = 5,477 m` | `Z = 5,478 m` |
| Pontos finitos | 236.084 | 236.084 |
| Frame | `camera_color_optical_frame` | `camera_color_optical_frame` |

O número de pontos e as distâncias foram preservados; somente os três eixos
geométricos foram convertidos. O build do novo executável e a suíte completa
terminaram com `69 testes, 0 erros, 0 falhas, 0 skips`.

## Registro de uma nova execução

Ao repetir o ensaio, registre:

```text
Data e hora:
Commit (`git rev-parse --short HEAD`):
Alterações locais (`git status --short`):
ROS_DISTRO:
Versão do Gazebo (`gz sim --versions`):
Modo: GUI / headless
Build: PASS / FAIL
Testes: PASS / FAIL
URDF/SDF: PASS / FAIL
Controladores ativos: PASS / FAIL
Frames e timestamps: PASS / FAIL
Publishers únicos: PASS / FAIL
Taxas medidas:
Observações:
Responsável:
```

Qualquer resultado fora das tolerâncias deve ser registrado como falha; não se
deve ajustar a tolerância apenas para fazer o ensaio passar.
