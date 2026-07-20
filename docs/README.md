# Documentação do DGBOT

Este diretório separa a documentação por domínio e distingue estado vivo de
evidência histórica. Se um snapshot datado divergir do código atual, prevalecem
o [status vivo](status.md), os fontes e uma nova validação reproduzível.

## Comece Pelo Seu Objetivo

| Objetivo | Sequência recomendada |
| --- | --- |
| Entender o AMR de forma macro | [Mapa visual](architecture/amr_architecture_map.md) → [contratos de interfaces](architecture/interface_contracts.md) → [perfis de execução](architecture/overview.md) |
| Preparar o workspace | [Fluxo de desenvolvimento](development/README.md) → [referência de terminal](development/terminal_reference.md) |
| Saber o que funciona hoje | [Status vivo](status.md) → [roadmap](roadmap.md) |
| Trabalhar com sensores reais | [Bringup de sensores](commissioning/real_sensors_bringup.md) → [validação de bancada](validation/real_sensors_bench_visual.md) |
| Investigar uma falha | [Estratégia de troubleshooting](troubleshooting/README.md) → caso específico |
| Preparar hardware real | [Hardware](hardware/README.md) → [safety](safety/README.md) → [commissioning](commissioning/README.md) |

## Estado e Planejamento

- [Status vivo do workspace](status.md): fonte canônica de prontidão atual.
- [Roadmap vivo da refatoração](roadmap.md): ordem e gates do trabalho futuro.
- [Status geral em 2026-06-01](project_status_2026-06-01.md): snapshot
  histórico, não instrução operacional atual.
- [Sprints](sprints/README.md): planejamento e evidências preservados por fase.

## Desenvolvimento

- [Preparação, build e testes](development/README.md)
- [Comandos Linux e ROS 2 para teste e debug](development/terminal_reference.md)

Valide os links locais depois de editar:

```bash
./tools/ws.bash docs
```

## Referências

- [Referencias ROS 2 usadas no DGBOT](references.md)

## Estrutura

- `architecture/`: pacotes, nós, tópicos, TF, protocolos e modos de execução.
  Comece pelo [mapa visual da arquitetura do AMR](architecture/amr_architecture_map.md).
- `commissioning/`: procedimentos de primeiro bringup e ativacao em campo.
- `decisions/`: decisoes tecnicas e seus motivos.
- `development/`: fluxo diário e referência de terminal.
- `hardware/`: hardware fisico, atuadores, controladores, Modbus e CANopen.
- `localization/`: EKF, odometria, frames e fusao de sensores.
- `navigation/`: Nav2, controladores, planners, costmaps e behavior trees.
- `safety/`: E-stop, watchdogs, limites e regras de seguranca.
- `sensors/`: LiDAR, IMU, cameras e demais sensores.
- `slam/`: SLAM Toolbox, mapas e validacao de mapeamento.
- `sprints/`: historico por sprint.
- `troubleshooting/`: diagnosticos de falhas e solucoes encontradas.
- `validation/`: evidencias, comandos e artefatos de validacao.
