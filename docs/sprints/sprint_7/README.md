# Sprint 7 — Sensores Reais

## Objetivo

Integrar sensores fisicos ao robo.

## Estado

Em validacao final, bloqueada por definicao mecanica da montagem final da
camera.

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
- RGB/depth. Concluido para a Intel RealSense D455 em bringup de bancada.
- Point cloud. Concluido para a Intel RealSense D455 em bringup de bancada.
- TF calibrada. Pendente ate a definicao mecanica final do chassi/suporte.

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
  LiDAR real, RealSense D455 e RViz sem Gazebo.
- RealSense D455 validada com RGB, depth e point cloud perto de 10 Hz.
- Bringup real de sensores validado em leitura numerica.
- Bancada visual aprovada no RViz: LaserScan, RGB, depth e point cloud sem
  falhas aparentes.

## Bloqueio Atual

A calibracao extrinseca final da RealSense depende da posicao mecanica final
no chassi. Como o robo passara por alteracoes mecanicas, nao vale congelar a
TF da camera agora.

## Pendencias

- Definir posicao mecanica final da RealSense no chassi.
- Calibrar TF fisico da camera apos a montagem final.
- Definir criterio de sincronizacao temporal para sensores reais antes de
  localizacao real.

## Criterio Para Encerrar

A Sprint 7 pode ser marcada como concluida quando:

- a montagem mecanica final da RealSense estiver definida;
- a TF `base_link`/`base_footprint` -> camera estiver calibrada;
- a validacao visual for repetida com a camera na posicao final;
- os topicos reais permanecerem estaveis durante teste de bancada.
