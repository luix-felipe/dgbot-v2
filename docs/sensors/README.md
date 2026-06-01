# Sensores

Documentacao dos sensores do DGBOT.

Inclui LiDAR, IMU, cameras, frames, topicos esperados, drivers reais e
equivalentes simulados.

## Sensores Documentados

- [OLEI LR-1BS5H](olei_lr_1bs5h_driver.md): driver ROS 2 via UDP 2368 para
  publicacao de `sensor_msgs/LaserScan`.
- [Bringup de sensores reais](../commissioning/real_sensors_bringup.md):
  procedimento para validar chassi/TF, LiDAR real, RealSense D455 e RViz sem
  Gazebo.
- [Validacao visual em bancada](../validation/real_sensors_bench_visual.md):
  checklist para observar LiDAR, RGB, depth e point cloud antes da integracao
  com localizacao.
