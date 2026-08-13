# dgbot_description

Descrição cinemática e visual do DGBOT-V2.

## Conteúdo

- `urdf/dgbot.urdf.xacro`: modelo principal;
- `urdf/lidar.xacro` e `urdf/camera.xacro`: geometria e frames dos sensores;
- `meshes/`: malhas CAD em milímetros;
- `rviz/description.rviz`: inspeção do modelo e da árvore TF;
- `worlds/minimal_world.sdf`: baseline validado da simulação sem sensores ou
  controle;
- `worlds/dgbot_world.sdf`: mundo histórico preservado fora do caminho mínimo;
- `worlds/factory_floor.sdf`: cenário industrial reutilizado pelo perfil
  integrado de `dgbot_sensors`;
- `launch/view_model.launch.py`: inspeção sem Gazebo ou atuadores;
- `launch/simulation.launch.py`: spawn determinístico no Gazebo Harmonic.

O modelo base não contém plugins, sensores simulados nem `ros2_control`. Essas
integrações pertencem às sprints de simulação e controle.

O LiDAR separa `lidar_mount_link`, que preserva a montagem mecânica invertida
do legado, de `laser_frame`, que mantém eixos canônicos para `LaserScan`. A
câmera possui frames de cor e profundidade, incluindo seus frames ópticos.
O pacote exporta também a raiz de recursos para o Gazebo resolver as malhas
referenciadas por `package://dgbot_description/...`.

## Inspeção

```bash
source /opt/ros/jazzy/setup.bash
colcon build --symlink-install --packages-select dgbot_description
source install/setup.bash
ros2 launch dgbot_description view_model.launch.py
```

Para executar sem RViz e sem GUI:

```bash
ros2 launch dgbot_description view_model.launch.py \
  launch_rviz:=false use_joint_state_publisher_gui:=false
```

## Simulação mínima

Com interface gráfica:

```bash
ros2 launch dgbot_description simulation.launch.py
```

Somente servidor, como usado no ensaio de estabilidade:

```bash
ros2 launch dgbot_description simulation.launch.py headless:=true gui:=false
```

O launch aceita `paused`, `x`, `y`, `z`, `roll`, `pitch` e `yaw`. O mundo usa
passo de `1 ms`, alvo de tempo real `1,0` e gravidade `-9,80665 m/s²`. Nesta
etapa, apenas `/clock` atravessa o `ros_gz_bridge`; controle, odometria e
sensores continuam deliberadamente ausentes.

## Limites do baseline

As dimensões, massas, inércias e poses foram reorganizadas e validadas
numericamente, mas continuam sendo um baseline derivado do CAD e do histórico.
Antes do hardware real, raio das rodas, wheelbase, bitola, massa e extrínsecas
dos sensores devem ser medidos no AMR e registrados em `docs/hardware.md`.

As malhas das rodas foram exportadas no referencial global do CAD. O XACRO
aplica offsets explícitos para recentrá-las no frame de cada junta; os arquivos
STL originais permanecem inalterados.

Para o mock, os centros das rodas seguem a bitola CAD de `0.54812 m`, o raio
geométrico é `0.048 m` e a colisão simplificada do chassi acompanha o envelope
vertical da malha. Damping e atrito específicos do Gazebo não pertencem a este
modelo neutro.
