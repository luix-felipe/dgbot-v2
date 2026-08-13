# DGBOT-V2

Workspace ROS 2 do robô móvel omnidirecional DGBOT.

O projeto foi reiniciado em 23 de julho de 2026. A base anterior foi removida
para que cada subsistema volte a ser implementado e validado em etapas. Somente
o URDF/XACRO existente e as malhas usadas por ele foram preservados.

## Plataforma-alvo

- Ubuntu 24.04
- ROS 2 Jazzy
- Gazebo Harmonic
- `colcon`

## Estrutura

```text
src/
├── robot/
│   ├── description/     # dgbot_description
│   ├── sensors/         # dgbot_sensors
│   └── hardware/        # dgbot_hardware
├── system/
│   ├── bringup/         # dgbot_bringup
│   ├── safety/          # dgbot_safety
│   ├── interfaces/      # dgbot_interfaces
│   └── cloud/           # dgbot_cloud
└── autonomy/
    ├── localization/    # dgbot_localization
    └── navigation/      # dgbot_navigation
```

Os diretórios físicos agrupam responsabilidades. Os nomes dos pacotes ROS 2
continuam usando o prefixo `dgbot_`.

## Estado atual

- Infraestrutura inicial do repositório criada.
- `dgbot_description` independente de hardware, com XACRO e árvore validados.
- Launch de inspeção do modelo com `robot_state_publisher`, joint states e RViz.
- Simulação mínima no Gazebo Harmonic validada sem controle ou sensores ativos.
- `dgbot_hardware` com backends `mock` e `sim`, interfaces das quatro rodas e
  controlador Mecanum validados para o escopo da Sprint 4.
- `dgbot_sensors` com LiDAR, IMU, câmera RGB-D, bridges mínimos e composição
  completa com o backend de rodas validada no Gazebo Harmonic.
- Demais pacotes reservados, mas ainda não implementados.

As dimensões e extrínsecas atuais formam um baseline de software derivado do
CAD. A calibração contra o AMR físico continua obrigatória antes da tração real.

## Uso básico

```bash
source /opt/ros/jazzy/setup.bash
colcon list
colcon build --symlink-install
source install/setup.bash
```

Para iniciar apenas o servidor da simulação mínima:

```bash
ros2 launch dgbot_description simulation.launch.py headless:=true gui:=false
```

O perfil atual publica somente a descrição/TF e faz bridge de `/clock`. Ainda
não há controle ou sensores nesse launch mínimo.

Para executar o modelo completo com rodas e sensores simulados:

```bash
ros2 launch dgbot_sensors sim_sensors.launch.py headless:=true gui:=false
```

Esse perfil expõe `/scan`, `/imu/data`, streams RGB-D, `/joint_states`,
`/cmd_vel/safe` e `/odom/raw`. Ele não acessa hardware real.

Para abrir o cenário industrial completo no Gazebo e observar o robô, sensores,
TF e odometria no RViz:

```bash
ros2 launch dgbot_sensors factory_sim.launch.py
```

O launch já abre as duas interfaces; não é necessário iniciar outro perfil em
paralelo.

## Documentação

- [Índice da documentação](docs/README.md)
- [Arquitetura do workspace](docs/architecture/workspace.md)
- [Backends de movimento e controlador Mecanum](docs/architecture/backends.md)
- [Modelo e perfil de sensores](docs/architecture/sensors.md)
- [Convenções de desenvolvimento](docs/development/conventions.md)
- [Testes e validação do modelo, rodas e sensores](docs/validation/model-sensors.md)
- [Contratos de arquitetura ROS 2](docs/contracts.md)
- [Hardware físico do AMR](docs/hardware.md)
- [Planejamento das sprints](docs/sprints.md)
- [Referências técnicas](docs/references.md)

## Segurança

Nenhum comando deste repositório está autorizado a movimentar o robô real
enquanto a cadeia de segurança, o E-stop físico e os limites dos acionamentos
não estiverem implementados e validados.
