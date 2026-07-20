# DGBOT — Planejamento das Sprints

> **Snapshot histórico.** Os estados abaixo registram o fechamento de cada
> sprint à época e não equivalem à prontidão da branch atual. Consulte o
> [status vivo](../status.md) e o [roadmap por gates](../roadmap.md). Safety é
> um gate transversal antes de qualquer tração real, independentemente de sua
> numeração histórica como Sprint 10.

Projeto: DGBOT — Autonomous Mobile Robot Industrial  
Stack principal: ROS 2 Jazzy + Gazebo Harmonic + Ubuntu 24.04  
Arquitetura alvo: Intel NUC + CLP Delta AS228T + CANopen + LiDAR OLEI LR-1BS5H  
Metodologia: SITL -> HIL -> Hardware Real

## Roadmap

| Sprint | Tema | Estado |
| --- | --- | --- |
| [Sprint 0](sprint_0/README.md) | Infraestrutura Base | Concluida |
| [Sprint 1](sprint_1/README.md) | Cinematica Mecanum + ros2_control | Concluida |
| [Sprint 2](sprint_2/README.md) | Sensores Simulados + EKF | Concluida |
| [Sprint 3](sprint_3/README.md) | SLAM 2D + Nav2 Base | Concluida com pendencias controladas |
| [Sprint 4](sprint_4/README.md) | Arquitetura Hibrida SIM/REAL | Parcial |
| [Sprint 5](sprint_5/README.md) | Comunicacao Industrial | Planejada |
| [Sprint 6](sprint_6/README.md) | Tracao Real | Planejada |
| [Sprint 7](sprint_7/README.md) | Sensores Reais | Em validacao final, bloqueada por mecanica |
| [Sprint 8](sprint_8/README.md) | Localizacao Real | Planejada |
| [Sprint 9](sprint_9/README.md) | Navegacao Autonoma Real | Planejada |
| [Sprint 10](sprint_10/README.md) | Seguranca Industrial | Prototipo inicial |
| [Sprint 11](sprint_11/README.md) | Cloud + Telemetria | Planejada |
| [Sprint 12](sprint_12/README.md) | Comissionamento Final | Planejada |

## Estados

- `Concluida`: entregas principais aceitas.
- `Em validacao final`: funcionalidade implementada, ainda em teste/ajuste.
- `Parcial`: parte da arquitetura ou infraestrutura ja existe, mas o criterio
  de aceite completo ainda nao foi atingido.
- `Prototipo inicial`: existe implementacao preliminar, ainda sem validacao
  industrial.
- `Planejada`: escopo definido, ainda nao executado.
