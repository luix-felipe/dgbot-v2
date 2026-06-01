# Bringup de Sensores Reais

## Objetivo

Subir o chassi logico do DGBOT e os sensores reais sem Gazebo, sem
`ros_gz_bridge`, sem fake hardware e sem Nav2.

Este procedimento valida a primeira camada do modo real:

```text
URDF/XACRO -> robot_state_publisher -> TF do chassi
LiDAR OLEI -> dgbot_sensors -> /scan
RViz -> visualizacao do robo e do LaserScan
```

## Launch Usado

Arquivo:

```text
src/dgbot_bringup/launch/real_sensors.launch.py
```

Nos iniciados:

- `robot_state_publisher`: publica a arvore TF fixa do robo a partir do URDF.
- `olei_lr_1bs5h_driver`: le pacotes UDP do LiDAR OLEI e publica `/scan`.
- `rviz2`: visualiza modelo, frames e LaserScan.

O parametro `use_sim_time` fica `False`, porque este launch nao usa relogio de
simulacao vindo do Gazebo.

## Pre-condicoes

- LiDAR OLEI LR-1BS5H energizado.
- Cabo Ethernet conectado ao NUC.
- Interface Ethernet correta identificada, atualmente `enp87s0`.
- Pacotes UDP chegando na porta `2368`.
- Workspace buildado com `dgbot_sensors` e `dgbot_bringup`.

## Build

```bash
colcon build --symlink-install --packages-select dgbot_sensors dgbot_bringup
```

Como funciona:

- `colcon build`: compila/instala pacotes ROS 2 do workspace.
- `--symlink-install`: instala usando links simbolicos, melhor para desenvolvimento.
- `--packages-select`: limita o build aos pacotes listados.
- `dgbot_sensors dgbot_bringup`: pacotes afetados por este bringup.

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
- `real_sensors.launch.py` sobe chassi/TF, driver OLEI e RViz.
- `/scan` real foi observado funcionando.
- O bringup real ficou separado do `sim.launch.py`.

## Proximos Passos

- Integrar a camera real no mesmo padrao.
- Adicionar TF fisico calibrado da camera.
- Criar validacao de imagem, profundidade e point cloud.
- Evoluir para `real_localization.launch.py` com EKF/SLAM/AMCL.
- Criar `hybrid.launch.py` somente depois de definir regras de tempo entre
  sensores reais e Gazebo.
