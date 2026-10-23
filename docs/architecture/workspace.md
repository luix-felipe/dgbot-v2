# Arquitetura do Workspace

## Domínios

```text
robot      descrição física, sensores e acesso ao hardware
system     contratos, segurança, inicialização e integrações externas
autonomy   estimação de estado, localização, SLAM e navegação
```

## Pacotes e reservas

| Caminho | Pacote ROS 2 | Responsabilidade |
|---|---|---|
| `src/robot/description` | `dgbot_description` | Modelo, malhas, TF e recursos de simulação |
| `src/robot/sensors` | `dgbot_sensors` | Sensores simulados e físicos |
| `src/robot/hardware` | `dgbot_hardware` | backends `ros2_control` mock, Gazebo e hardware real |
| `src/system/interfaces` | `dgbot_interfaces` | Mensagens, serviços e actions próprias |
| `src/system/bringup` | `dgbot_bringup` | Entradas de execução e configurações integradas |
| `src/system/safety` | `dgbot_safety` | Watchdogs, intertravamentos e parada segura |
| `src/system/cloud` | `dgbot_cloud` | Telemetria e integrações externas |
| `src/autonomy/localization` | `dgbot_localization` | EKF e perfis separados de SLAM/mapeamento |
| `src/autonomy/navigation` | `dgbot_navigation` | Nav2 e missões |

Até a Sprint 11 estão implementados `dgbot_description`, `dgbot_hardware`,
`dgbot_sensors`, `dgbot_localization`, `dgbot_navigation`, `dgbot_safety` e
`dgbot_bringup`. Interfaces e cloud continuam reservados, sem pacote ROS 2.

`colcon` descobre pacotes recursivamente, portanto os agrupamentos intermediários
não alteram os nomes nem o uso dos pacotes ROS 2.

## Dependências

O fluxo principal planejado é:

```text
description → simulation/hardware → sensors → localization → navigation
                         ↓
                      safety
                         ↓
                       bringup
```

Interfaces próprias só serão criadas quando uma interface padrão do ROS 2 não
representar corretamente o contrato necessário. Os contratos aprovados estão
em [Contratos de Arquitetura ROS 2](../contracts.md).

A separação entre controlador e backends está definida em
[Backends de Movimento e Controlador Mecanum](backends.md).
O overlay de sensores e seus bridges está definido em
[Modelo e perfil de sensores](sensors.md).
O EKF e a transferência de autoridade do TF estão definidos em
[Estimação de Estado Local](localization.md).
O perfil SLAM e a persistência de mapas estão em
[Mapeamento 2D](mapping.md), aprovado em simulação na Sprint 8.
A composição de AMCL, Nav2 e missão está em [Navegação simulada](navigation.md).
A autoridade de comando e seus modos de falha estão em
[Segurança lógica](safety.md).
A composição integrada, a prontidão e o encerramento estão em
[Bringup e perfis](bringup.md).
A observação industrial C++ somente leitura e sua bancada sintética estão em
[Comunicação industrial](industrial.md). Não constituem backend de tração real
nem aceite do CLP físico.
