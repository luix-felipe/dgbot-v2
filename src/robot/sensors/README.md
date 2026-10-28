# dgbot_sensors

Perfil dos sensores simulados do DGBOT-V2 para ROS 2 Jazzy e Gazebo
Harmonic.

Inclui também instrumentação C++ **offline/sintética** da Sprint 14, com
preflight e replay restrito; não contém driver físico OLEI/RealSense. Estado,
comandos, inventário e limites estão na documentação central:
[validação de sensores](../../../docs/validation/sensors.md).

## Responsabilidade

- compor o modelo de rodas de `dgbot_hardware` com LiDAR, IMU e câmera RGB-D;
- carregar um mundo com os sistemas `Sensors` e `Imu` do Gazebo;
- converter somente dados de sensores de Gazebo Transport para ROS 2;
- corrigir a convenção de eixos da nuvem RGB-D do Gazebo Harmonic;
- expor os nomes, frames e QoS definidos em `docs/contracts.md`.

Este pacote não contém controlador de movimento, odometria própria ou driver
físico. O modelo neutro continua em `dgbot_description`.

## Execução

```bash
source /opt/ros/jazzy/setup.bash
colcon build --symlink-install
source install/setup.bash
ros2 launch dgbot_sensors sim_sensors.launch.py
```

Somente servidor:

```bash
ros2 launch dgbot_sensors sim_sensors.launch.py headless:=true gui:=false
```

Perfil integrado no chão de fábrica, com Gazebo e RViz:

```bash
ros2 launch dgbot_sensors factory_sim.launch.py
```

Uma carga útil opcional é propagada por toda a composição:

```bash
ros2 launch dgbot_sensors factory_sim.launch.py payload_mass:=20.0
```

Esse launch reutiliza o perfil completo acima e acrescenta apenas o RViz. O
robô nasce em `x=4.0`, `y=0.0`, voltado para as estantes. As duas interfaces
podem ser controladas independentemente com `gui:=false` e
`launch_rviz:=false`.

Interfaces esperadas:

- `/scan` a 15 Hz, no `laser_frame`;
- `/imu/data` a 50 Hz, no `imu_link`;
- `/camera/color/image_raw` e `/camera/color/camera_info` a 30 Hz;
- `/camera/depth/image_rect_raw` e `/camera/depth/points` a 30 Hz.

Internamente, o bridge recebe a nuvem do Gazebo em
`/camera/depth/points_raw`. O nó C++ `rgbd_point_cloud_corrector` converte os
valores nativos `(+X frente, +Y esquerda, +Z cima)` para o padrão óptico ROS
`(+Z frente, +X direita, +Y baixo)` e publica o contrato estável
`/camera/depth/points`. Aplicações e RViz não devem consumir o tópico `_raw`.

## Limites do baseline

Resolução, campo de visão, alcance e ruído foram recuperados do modelo legado.
As poses atuais derivam do CAD/histórico. A câmera simulada usa centros ópticos
de cor e profundidade coincidentes e publica ambos no
`camera_color_optical_frame`; o frame de profundidade separado já existe na
árvore para receber a calibração do equipamento real.

Nenhum desses valores substitui medição de extrínsecas, intrínsecas, taxas e
ruído no AMR físico.
