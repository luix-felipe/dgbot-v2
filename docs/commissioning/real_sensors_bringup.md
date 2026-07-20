# Bringup de Sensores Reais

## Objetivo

Subir o chassi logico do DGBOT e os sensores reais sem Gazebo, sem
`ros_gz_bridge`, sem fake hardware e sem Nav2.

Este procedimento valida a primeira camada do modo real:

```text
URDF/XACRO -> robot_state_publisher -> TF do chassi
LiDAR OLEI -> dgbot_sensors -> /scan
RealSense D455 -> RGB, depth e point cloud
RViz -> visualizacao do robo e dos sensores
```

## Launch Usado

Arquivo:

```text
src/dgbot_bringup/launch/real_sensors.launch.py
```

Nos iniciados:

- `robot_state_publisher`: publica a arvore TF fixa do robo a partir do URDF.
- `olei_lr_1bs5h_driver`: le pacotes UDP do LiDAR OLEI e publica `/scan`.
- `realsense2_camera`: publica RGB, depth, point cloud e frames da D455.
- `rviz2`: visualiza modelo, frames, LaserScan, imagens e point cloud.

O parametro `use_sim_time` fica `False`, porque este launch nao usa relogio de
simulacao vindo do Gazebo.

## Pre-condicoes

- LiDAR OLEI LR-1BS5H energizado.
- Cabo Ethernet conectado ao NUC.
- Interface Ethernet correta identificada, atualmente `enp87s0`.
- Pacotes UDP chegando na porta `2368`.
- RealSense D455 conectada via USB 3.
- Workspace buildado com `dgbot_sensors` e `dgbot_bringup`.

## Build

```bash
./tools/ws.bash build
```

Como funciona:

- `ws.bash build`: carrega ROS e executa `colcon build --symlink-install`.
- o build completo garante que bringup, description, sensores e dependências
  locais usadas pelo Xacro estejam no mesmo overlay.

`--packages-select dgbot_sensors dgbot_bringup` só é adequado como build
incremental depois de um baseline completo; ele não constrói dependências
locais ausentes.

Depois:

```bash
source install/setup.bash
```

Como funciona:

- `source`: carrega o script no terminal atual.
- `install/setup.bash`: coloca os pacotes buildados no ambiente ROS 2.

## Teste Seguro do Launch

```bash
ros2 launch dgbot_bringup real_sensors.launch.py --show-args
```

Como funciona:

- `ros2 launch`: prepara um arquivo de launch ROS 2.
- `dgbot_bringup`: pacote onde esta o launch.
- `real_sensors.launch.py`: launch de sensores reais.
- `--show-args`: mostra argumentos disponiveis sem iniciar os nos.

## Execucao

```bash
ros2 launch dgbot_bringup real_sensors.launch.py
```

Resultado esperado:

- RViz abre.
- O modelo do chassi aparece.
- O `laser_frame` existe na arvore TF.
- O topico `/scan` publica dados reais do OLEI.
- A RealSense publica RGB, depth e point cloud.

## Validacao

Em outro terminal:

```bash
source install/setup.bash
ros2 topic hz /scan
```

Resultado esperado:

```text
average rate: 10.0
```

Ler uma mensagem:

```bash
ros2 topic echo /scan --once
```

Campos esperados:

```text
frame_id: laser_frame
angle_min: -2.356194
angle_max: 2.356194
range_min: 0.2
range_max: 25.0
```

Verificar TF do LiDAR:

```bash
ros2 run tf2_ros tf2_echo base_footprint laser_frame
```

Como funciona:

- `ros2 run`: executa um executavel de um pacote.
- `tf2_ros`: pacote que fornece ferramentas TF.
- `tf2_echo`: imprime a transformacao entre dois frames.
- `base_footprint laser_frame`: origem e destino da transformacao.

Validar topicos da camera:

```bash
ros2 topic list -t | rg 'camera|depth|color|points'
```

Medir frequencias:

```bash
ros2 topic hz /camera/camera/color/image_raw
ros2 topic hz /camera/camera/depth/image_rect_raw
ros2 topic hz /camera/camera/depth/color/points
```

Resultado observado:

```text
RGB: aproximadamente 10 Hz
depth: aproximadamente 10 Hz
point cloud: aproximadamente 10 Hz
```

## Escopo Fora Deste Launch

Este launch nao sobe:

- Gazebo.
- `ros_gz_bridge`.
- `ros2_control`.
- EKF.
- SLAM Toolbox.
- Nav2.
- Modbus.
- CANopen.

Essas camadas entram depois que sensores reais e TF estiverem estaveis.

## Estado Atual

Validado:

- `dgbot_bringup` depende de `dgbot_sensors`.
- `real_sensors.launch.py` sobe chassi/TF, driver OLEI, RealSense D455 e RViz.
- `/scan` real foi observado funcionando.
- RGB, depth e point cloud da RealSense foram observados funcionando.
- O bringup real ficou separado do `sim.launch.py`.

## Proximos Passos

- Repetir a [validacao visual de bancada](../validation/real_sensors_bench_visual.md)
  na branch/commit corrente e registrar a evidência.
- Adicionar TF fisico calibrado da camera.
- Evoluir para `real_localization.launch.py` com EKF/SLAM/AMCL.
- Criar `hybrid.launch.py` somente depois de definir regras de tempo entre
  sensores reais e Gazebo.
