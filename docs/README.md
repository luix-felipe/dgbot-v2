# Documentacao do DGBOT

Este diretorio separa a documentacao por dominio para facilitar a evolucao do
AMR entre simulacao, testes hibridos e robo real.

## Status Atual

- [Status geral do projeto em 2026-06-01](project_status_2026-06-01.md)

## Referencias

- [Referencias ROS 2 usadas no DGBOT](references.md)

## Estrutura

- `architecture/`: arquitetura do workspace, pacotes e modos de execucao.
- `commissioning/`: procedimentos de primeiro bringup e ativacao em campo.
- `decisions/`: decisoes tecnicas e seus motivos.
- `hardware/`: hardware fisico, atuadores, controladores, Modbus e CANopen.
- `localization/`: EKF, odometria, frames e fusao de sensores.
- `navigation/`: Nav2, controladores, planners, costmaps e behavior trees.
- `safety/`: E-stop, watchdogs, limites e regras de seguranca.
- `sensors/`: LiDAR, IMU, cameras e demais sensores.
- `slam/`: SLAM Toolbox, mapas e validacao de mapeamento.
- `sprints/`: historico por sprint.
- `troubleshooting/`: diagnosticos de falhas e solucoes encontradas.
- `validation/`: evidencias, comandos e artefatos de validacao.
