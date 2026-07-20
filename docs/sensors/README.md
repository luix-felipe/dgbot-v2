# Sensores

Este domínio mantém drivers, parâmetros, frames e contratos para LiDAR, câmera
e IMU, procurando oferecer os mesmos tópicos às camadas superiores em simulação
e no robô real.

## Matriz Atual

| Sensor | Simulação | Real | Contrato principal |
| --- | --- | --- | --- |
| LiDAR 2D | Gazebo via `ros_gz_bridge` | OLEI LR-1BS5H via UDP 2368 | `/scan`, `laser_frame` |
| Câmera RGBD | Gazebo | RealSense D455 via USB 3 | imagens, depth, point cloud e TF |
| IMU | Gazebo via bridge | Não definida; IMU da D455 desativada | `/imu/data` apenas em sim |

O perfil `real_sensors` sobe chassi/TF, OLEI, D455 e RViz sem Gazebo, Nav2,
`ros2_control` ou tração.

## Arquivos Principais

- `src/dgbot_sensors/dgbot_sensors/olei_lr_1bs5h_driver.py`
- `src/dgbot_sensors/config/real/olei_lr_1bs5h.yaml`
- `src/dgbot_sensors/launch/olei_lr_1bs5h.launch.py`
- `src/dgbot_sensors/launch/realsense_d455.launch.py`
- `src/dgbot_bringup/launch/real_sensors.launch.py`

## Diagnóstico Rápido

```bash
ros2 topic list -t | rg 'scan|camera|imu|points'
ros2 topic info --verbose /scan
ros2 topic hz /scan
ros2 topic echo /scan --field header --once --timeout 5
ros2 run tf2_ros tf2_echo base_footprint laser_frame
```

Comandos de rede, USB, largura de banda e QoS ficam na
[referência de terminal](../development/terminal_reference.md#lidar-olei--hw).
Não altere IP da interface usando um endereço histórico sem confirmar o plano
de rede do laboratório.

## Procedimentos e Evidências

- [OLEI LR-1BS5H](olei_lr_1bs5h_driver.md): formato, configuração e driver.
- [Bringup de sensores reais](../commissioning/real_sensors_bringup.md):
  inicialização segura da bancada.
- [Validação visual em bancada](../validation/real_sensors_bench_visual.md):
  LiDAR, RGB, depth e point cloud.

## Próximo Trabalho

- medir perda de pacotes, frequência e timestamps do OLEI;
- calibrar montagem e autoridade TF da D455;
- definir a IMU real e sua sincronização;
- criar testes funcionais com pacotes gravados, além de lint;
- separar parâmetros reais e híbridos por cenário.
