# Sprint 7 — Sensores Reais

## Objetivo

Integrar sensores fisicos ao robo.

## Estado

Em andamento.

## Sensores

- OLEI LR-1BS5H.
- Intel RealSense D455.

## Escopo Tecnico

- Driver LiDAR.
- Driver camera.
- Calibracao TF.
- Sincronizacao temporal.

## Entregas

- `/scan` real. Concluido para o OLEI LR-1BS5H.
- RGB/depth.
- TF calibrada.

## Criterios de Aceite

- Scan estavel.
- Sem drift severo.
- Baixa perda de pacote.

## Observacoes

- LiDAR invertido continua valido.
- Manter `laser_frame`.

## Progresso Atual

- Driver ROS 2 do OLEI LR-1BS5H criado em `dgbot_sensors`.
- Pacotes UDP na porta `2368` decodificados para `sensor_msgs/LaserScan`.
- `real_sensors.launch.py` criado em `dgbot_bringup` para subir chassi/TF,
  LiDAR real e RViz sem Gazebo.
- Bringup real de sensores validado.

## Pendencias

- Integrar camera real.
- Calibrar TF fisico da camera.
- Validar RGB, depth e point cloud.
- Definir criterio de sincronizacao temporal para sensores reais.
