# Decisoes Tecnicas

Registre aqui decisoes que afetam arquitetura, seguranca, hardware ou operacao.

Cada decisao deve responder:

- qual problema estava sendo resolvido;
- quais alternativas foram consideradas;
- qual decisao foi tomada;
- quais riscos ou custos foram aceitos.

# Decisoes Arquiteturais Congeladas

Estas decisoes representam a base tecnica do DGBOT e nao devem ser alteradas
durante desenvolvimento normal sem uma revisao formal.

## Plataforma

- ROS 2 Jazzy
- Gazebo Harmonic
- ros_gz
- Ogre2
- Intel NUC onboard

## Hardware Industrial

- CLP Delta AS228T
- CANopen CiA 402
- LiDAR OLEI LR-1BS5H

## Controle e Mobilidade

- ros2_control
- Mecanum omnidirecional
- fake_hardware ate estabilizacao real

## Localizacao e Sensores

- EKF priorizando yaw da IMU
- LiDAR invertido por requisito mecanico real
