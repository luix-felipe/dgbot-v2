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
- Pacote mínimo `dgbot_description` disponível.
- URDF/XACRO e malhas anteriores preservados, ainda não revalidados.
- Demais pacotes reservados, mas ainda não implementados.

O XACRO preservado ainda referencia parâmetros do antigo `dgbot_hardware`.
Essa dependência será removida ou redefinida antes de considerar a descrição do
robô validada.

## Uso básico

```bash
source /opt/ros/jazzy/setup.bash
colcon list
colcon build --symlink-install
source install/setup.bash
```

Não há launch de simulação, controle ou hardware real nesta base inicial.

## Documentação

- [Índice da documentação](docs/README.md)
- [Arquitetura do workspace](docs/architecture/workspace.md)
- [Convenções de desenvolvimento](docs/development/conventions.md)
- [Contratos de arquitetura ROS 2](docs/contracts.md)
- [Hardware físico do AMR](docs/hardware.md)
- [Planejamento das sprints](docs/sprints.md)

## Segurança

Nenhum comando deste repositório está autorizado a movimentar o robô real
enquanto a cadeia de segurança, o E-stop físico e os limites dos acionamentos
não estiverem implementados e validados.
