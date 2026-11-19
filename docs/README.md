# Documentação

Esta documentação descreve a nova implementação do DGBOT-V2. Decisões e
evidências antigas sobre o AMR foram catalogadas em [hardware físico](hardware.md),
sem restaurar drivers/configurações antigos nem tratá-los como calibração atual.

## Por onde começar

- **Retomada no NUC:** [instruções para o agente](../AGENTS.md#retomada-no-nuc)
  e [estado da entrega/recebimento](development/installation.md#ponto-de-passagem-em-19112026).
- [Ambiente ROS 2 independente e workspace: Ubuntu nativo e WSL2](development/installation.md).
- [Roteiro de migração para o NUC](development/installation.md#migração-do-dgbot-para-o-nuc).
- [Uso e atalhos Make](../README.md#atalhos-com-make), [Makefile](../Makefile) e
  [convenções de desenvolvimento](development/conventions.md).
- [Orientações para agentes](../AGENTS.md) e
  [dependências Python e ROS](development/conventions.md#dependências-python-e-ros)
  ([requirements.txt](../requirements.txt)).
- [Contratos aprovados](contracts.md) e [estado das sprints](sprints.md).

Em 28/10/2026, as Sprints 0–11 estão concluídas nos seus escopos de software e
simulação. A Sprint 12 tem aceite offline; a 13 tem protótipo offline e gates
físicos pendentes. A [Sprint 14](sprints.md#sprint-14--sensores-físicos) tem
instrumentação offline parcial de 14B; drivers, calibração e gates físicos
permanecem pendentes. A
[revisão de rastreabilidade da Sprint 13](validation/industrial.md#rastreabilidade--revisão-de-28102026)
registra a ausência dos logs temporários originais; não é uma nova validação.
A [Sprint 15](sprints.md#sprint-15--localização-e-navegação-reais) possui
execução offline parcial de 15A/15B: monitor/gate/lease e benchmark sintéticos,
separados dos gates físicos ainda pendentes de 13/14/15.
A [revalidação consolidada em 06/11](validation/autonomy.md#revalidação-local--consolidada-em-06112026)
fecha o timeout da localização, mas mantém o gate integrado pendente: três
reprovações na rodada nativa, apesar do aceite posterior de um caso SLAM isolado.

Ponto de passagem de 19/11/2026: a
[regressão sem Gazebo na origem](validation/autonomy.md#regressão-local-antes-do-nuc--consolidada-em-19112026)
aprovou sete pacotes, 620 estáticos e 91 mock principais + cinco de bringup.
O destino ainda não foi validado nesta entrega. O instalador, o replay
numérico do EKF, a instrumentação temporal e o roteiro estão disponíveis;
as três reprovações simuladas e os gates físicos permanecem abertos.

## Índice

- [Arquitetura do workspace](architecture/workspace.md)
- [Backends de movimento e controlador Mecanum](architecture/backends.md)
- [Modelo e perfil de sensores](architecture/sensors.md)
- [Instrumentação offline e gates físicos — Sprint 14](validation/sensors.md)
- [Estimação de estado local](architecture/localization.md)
- [Mapeamento 2D e persistência](architecture/mapping.md)
- [Convenções de desenvolvimento e CI](development/conventions.md)
- [Testes e validação do modelo, rodas e sensores](validation/model-sensors.md)
- [Modelo DGBOT derivado do CAD](validation/cad-model.md)
- [Validação de movimento Mecanum e odometria](validation/motion.md)
- [Validação da localização e EKF](validation/localization.md)
- [Relatório da Sprint 7](validation/sprint7-report.md)
- [Validação do mapeamento — Sprint 8](validation/mapping.md)
- [Relatório da Sprint 8](validation/sprint8-report.md)
- [Navegação simulada](architecture/navigation.md)
- [Autonomia offline e gates físicos — Sprint 15](validation/autonomy.md)
- [Segurança lógica e autoridade de comando](architecture/safety.md)
- [Validação da navegação — Sprint 9](validation/navigation.md)
- [Relatório da Sprint 9](validation/sprint9-report.md)
- [Validação da segurança lógica — Sprint 10](validation/safety.md)
- [Relatório da Sprint 10](validation/sprint10-report.md)
- [Bringup e perfis](architecture/bringup.md)
- [Validação do bringup — Sprint 11](validation/bringup.md)
- [Relatório da Sprint 11](validation/sprint11-report.md)
- [Comunicação industrial: leitura e protótipo de tração](architecture/industrial.md)
- [Validação industrial — Sprints 12 e 13](validation/industrial.md)
- [Registro de rastreabilidade da Sprint 13](validation/sprint13-evidence.json)
- [Relatório da Sprint 12](validation/sprint12-report.md)
- [Mapas aprovados](../maps/README.md)
- [Contratos de arquitetura ROS 2](contracts.md)
- [Hardware físico do AMR](hardware.md)
- [Planejamento das sprints](sprints.md)
- [Referências técnicas](references.md)

Documentos novos devem registrar o estado efetivamente validado. Hipóteses,
pendências e resultados históricos devem ser identificados explicitamente.
