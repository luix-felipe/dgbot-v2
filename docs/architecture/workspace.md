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
| `src/robot/sensors` | `dgbot_sensors` | Sensores simulados; integração física planejada na Sprint 14 |
| `src/robot/hardware` | `dgbot_hardware` | Backends mock/Gazebo, leitura industrial e protótipo de tração sintético; tração física pendente |
| `src/system/interfaces` | `dgbot_interfaces` | Reserva para mensagens, serviços e actions próprias, se necessários |
| `src/system/bringup` | `dgbot_bringup` | Entradas de execução e configurações integradas |
| `src/system/safety` | `dgbot_safety` | Arbitragem e parada lógica; não substitui safety físico |
| `src/system/cloud` | `dgbot_cloud` | Reserva para telemetria e integrações externas |
| `src/autonomy/localization` | `dgbot_localization` | EKF e perfis separados de SLAM/mapeamento |
| `src/autonomy/navigation` | `dgbot_navigation` | Nav2 e missões |

Em 28/10/2026, os sete pacotes implementados são `dgbot_description`, `dgbot_hardware`,
`dgbot_sensors`, `dgbot_localization`, `dgbot_navigation`, `dgbot_safety` e
`dgbot_bringup`. Interfaces e cloud continuam reservados, sem pacote ROS 2.
As Sprints 12 e 13 ampliaram `dgbot_hardware` com leitura industrial e tração
sintética offline, sem liberar hardware real. A Sprint 14 acrescenta
instrumentação sintética em `dgbot_sensors`; seus drivers/gates físicos permanecem pendentes.

`colcon` descobre pacotes recursivamente, portanto os agrupamentos intermediários
não alteram os nomes nem o uso dos pacotes ROS 2.

## Dependências

As dependências de composição e os fluxos de execução são distintos:

```text
bringup compõe: description + hardware + sensors + localization + navigation + safety

dados:    hardware/sensors → localization → navigation
comando:  navigation/teleop → safety → Mecanum → hardware
```

O fluxo integrado está disponível em simulação; o backend mock cobre rodas e
segurança lógica sem sensores físicos. A cadeia TCP sintética é um ensaio
separado. Esses caminhos não tornam `real`/`hybrid` operacionais.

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
A observação industrial C++ somente leitura, sua bancada sintética e o
protótipo de tração offline estão em [Comunicação industrial](industrial.md).
Nem o plugin carregável nem os testes loopback constituem aceite do CLP,
dos drives ou da tração física.
