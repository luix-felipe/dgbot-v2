# Sprint 2 — Sensores Simulados + EKF

## Objetivo

Adicionar percepcao simulada e fusao sensorial.

## Estado

Concluida.

## Escopo Tecnico

- LiDAR simulado.
- IMU simulada.
- Camera simulada.
- Bridges ROS/Gazebo.
- `robot_localization`.
- EKF.
- Watchdog inicial.

## Entregas

- `/scan`
- `/imu`
- `/camera`
- `/tf`
- EKF operacional.

## Criterios de Aceite

- Odometria fundida.
- TF consistente.
- Scan publicado.
- Sem loops de TF.

## Problemas Encontrados

- LiDAR sem publisher real.
- Auto-interseccao.
- `render_engine` incompativel.

## Correcao Aplicada

- `render_engine=ogre2`.
- Reposicionamento do LiDAR.
- Remocao da collision do `laser_frame`.
