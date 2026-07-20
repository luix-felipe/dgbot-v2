# Localização

Este domínio define odometria, fusão de sensores, frames e covariâncias. Ele
faz a ponte entre dados físicos e a pose consumida por SLAM/Nav2.

## Contrato Atual em Simulação

```text
/odom --------\
               -> ekf_filter_node -> /odometry/filtered
/imu/data ----/

SLAM Toolbox: map -> odom
Gazebo/EKF:    odom -> base_footprint  (autoridade ainda ambígua)
```

Configurações:

- `src/dgbot_localization/config/sim/ekf.yaml`
- `src/dgbot_localization/config/sim/slam_params.yaml`

O EKF está em 2D, publica TF e combina `/odom` com `/imu/data`. Nav2 ainda usa
`/odom`, não `/odometry/filtered`. Gazebo e EKF podem publicar a mesma
transformação `odom -> base_footprint`; isso deve ser resolvido antes de ajustar
ganhos ou portar os parâmetros para o robô real.

## Decisões Pendentes

- escolher uma única autoridade de `odom -> base_footprint` por perfil;
- escolher a odometria oficial consumida pelo Nav2;
- medir covariâncias e revisar confiança em yaw/aceleração;
- definir fonte e montagem da IMU real;
- definir timestamps e sincronização entre CLP, sensores e NUC.

A D455 atual publica RGB, depth e point cloud, mas gyro e acelerômetro estão
desativados no wrapper. Portanto ela não fecha hoje o requisito de IMU real.

## Verificação Rápida

Com o perfil apropriado ativo:

```bash
ros2 topic hz /odom
ros2 topic hz /odometry/filtered
ros2 topic hz /imu/data
ros2 topic info --verbose /tf
ros2 run tf2_ros tf2_echo odom base_footprint
ros2 param dump /ekf_filter_node
```

Antes de considerar a camada estável, confirme frame IDs, monotonicidade de
timestamp, frequência, covariância não fictícia, ausência de saltos e uma única
autoridade TF. Mais comandos estão na
[referência de terminal](../development/terminal_reference.md#tf-e-tempo--seguro).

## Próximo Trabalho

1. fechar TF e fonte de odometria em simulação;
2. criar teste que detecte transformações concorrentes;
3. definir e caracterizar odometria/IMU reais;
4. criar parâmetros `real` próprios, sem copiar implicitamente o perfil `sim`;
5. validar drift, rotação, movimento lateral e recuperação de sensor.
