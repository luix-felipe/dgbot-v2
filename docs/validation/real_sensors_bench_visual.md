# Validacao Visual em Bancada — Sensores Reais

## Objetivo

Validar os sensores reais do DGBOT em bancada, com leitura numerica e visual,
antes de conectar essa percepcao com localizacao, SLAM, Nav2 ou movimento real.

Escopo desta validacao:

```text
LiDAR OLEI LR-1BS5H -> /scan
RealSense D455 -> RGB, depth e point cloud
robot_state_publisher -> TF do chassi
RViz -> visualizacao
```

Os resultados abaixo registram uma observação de bancada anterior, mas o
documento original não fixou branch/commit. Para liberar a camada atual, repita
o procedimento e registre o contexto mínimo descrito no
[índice de validação](README.md).

## Pre-condicoes

- LiDAR OLEI LR-1BS5H energizado e conectado via Ethernet.
- RealSense D455 conectada via USB 3.
- Workspace buildado.
- Launch `real_sensors.launch.py` funcionando.
- Bancada com objetos em diferentes distancias para validar variacao visual.

## Bringup

```bash
source /opt/ros/jazzy/setup.bash
source install/setup.bash
```

Como funciona:

- `source`: carrega um script no terminal atual.
- `install/setup.bash`: disponibiliza os pacotes ROS 2 buildados no workspace.

```bash
ros2 launch dgbot_bringup real_sensors.launch.py
```

Como funciona:

- `ros2 launch`: inicia um launch ROS 2.
- `dgbot_bringup`: pacote que contem o launch.
- `real_sensors.launch.py`: sobe chassi/TF, LiDAR, camera e RViz.

## Validacao Numerica

Listar topicos principais:

```bash
ros2 topic list -t | rg 'scan|camera|depth|color|points'
```

Como funciona:

- `ros2 topic list -t`: lista topicos ROS 2 ativos e seus tipos.
- `|`: envia a saida do primeiro comando para o segundo.
- `rg`: filtra as linhas pelos nomes de sensores relevantes.

Medir frequencia do LiDAR:

```bash
ros2 topic hz /scan
```

Medir frequencia RGB:

```bash
ros2 topic hz /camera/camera/color/image_raw
```

Medir frequencia depth:

```bash
ros2 topic hz /camera/camera/depth/image_rect_raw
```

Medir frequencia da point cloud:

```bash
ros2 topic hz /camera/camera/depth/color/points
```

Resultado observado na bancada:

```text
/scan: aproximadamente 10 Hz
RGB: aproximadamente 10 Hz
depth: aproximadamente 10 Hz
point cloud: aproximadamente 10 Hz
```

## Validacao Visual no RViz

No RViz:

- Usar um fixed frame existente na arvore TF, como `base_footprint`.
- Adicionar display `RobotModel`.
- Adicionar display `LaserScan` no topico `/scan`.
- Adicionar display `Image` para RGB.
- Adicionar display `Image` para depth, se necessario.
- Adicionar display `PointCloud2` para a point cloud da RealSense.

Topicos esperados:

```text
/scan
/camera/camera/color/image_raw
/camera/camera/depth/image_rect_raw
/camera/camera/depth/color/points
```

Validacoes praticas:

- Aproximar e afastar um objeto do LiDAR e observar alteracao do LaserScan.
- Mover um objeto na frente da RealSense e observar RGB/depth.
- Conferir se a point cloud aparece orientada de forma coerente.
- Conferir se nao existe erro vermelho de TF no RViz.
- Conferir se o chassi e os sensores aparecem no mesmo conjunto de frames.

## Criterios de Aceite

- `/scan` publica em taxa estavel perto de 10 Hz.
- RGB publica em taxa estavel perto de 10 Hz.
- Depth publica em taxa estavel perto de 10 Hz.
- Point cloud publica em taxa estavel perto de 10 Hz.
- RViz mostra LaserScan e dados da camera sem travar.
- Nao ha disputa entre sensores reais e topicos simulados.
- Gazebo e `ros_gz_bridge` permanecem fora deste bringup.

## Riscos a Observar

- Duplicidade de TF entre URDF e driver RealSense.
- Frame da point cloud desalinhado com o chassi.
- USB operando em modo abaixo do esperado.
- Perda de pacotes do LiDAR na interface Ethernet.
- RViz pesado ao exibir point cloud continuamente.

## Proximo Passo Apos Bancada

Depois da validacao visual em bancada:

- calibrar a pose fisica da RealSense no URDF;
- decidir se a TF da camera sera publicada pelo driver, pelo URDF ou por uma
  composicao controlada;
- registrar evidencias de RViz;
- preparar a camada de localizacao real.
