# Relatório de aceite — Sprint 10

**Data:** 25 de setembro de 2026  
**Regressão mais recente:** 21 de outubro de 2026
**Resultado:** aprovada para software, backend mock e simulação  
**Fora do escopo:** AMR físico, CLP, relé de segurança, STO e certificação NR-12

## Resultado entregue

`dgbot_safety` passou a ser a única autoridade de `/cmd_vel/safe`. O nó C++
`command_safety` recebe as fontes separadas de navegação, teleop e teste,
arbitra por prioridade e validade, aplica watchdogs em tempo ROS e monotônico,
mantém E-stop lógico latched e audita publishers concorrentes.

A cadeia de navegação foi migrada sem bypass:

```text
Nav2 -> smoother -> collision monitor -> cmd_vel/nav_candidate
     -> sim_command_gate -> cmd_vel/nav -> command_safety -> cmd_vel/safe
     -> mecanum_drive_controller -> rodas
```

Os perfis de localização, mapeamento e navegação incluem a autoridade final.
Os validadores de movimento publicam em `/cmd_vel/test`, habilitado somente no
perfil isolado de teste. Uma verificação estática falha caso novo código de
produção tente criar outro publisher de `/cmd_vel/safe`.

## Evidências

Build limpo: 6 pacotes concluídos. A suíte padrão registrou 150 testes, sem
falhas, erros ou skips. O launch de safety carregou e expôs os argumentos
`config`, `use_sim_time`, `enabled_on_start`, `allow_test_source` e
`require_estop_heartbeat`.

| Gate | Resultado |
|---|---|
| Contratos/configuração/integrações | 150/150 testes padrão |
| DDS: arbitragem, fallback, inválidos, timeout, clock, E-stop, reset, concorrência e reinício | 4/4 cenários |
| Backend mock sob E-stop, perda da fonte e morte/reinício do safety | 1/1 cenário |
| Integração sintética gate Nav2 -> safety, inválidos e timeout | 1/1 cenário |
| Movimento Mecanum completo pelo safety, mock | 12/12 casos |
| Movimento Mecanum completo pelo safety, Gazebo | 12/12 casos |
| Regressão Nav2 A -> B -> A, 0 kg e 20 kg | 2/2 missões |
| Cancelamento, perda de scan, obstáculo e timeout de missão | 1/1 cenário |

Métricas de parede observadas no gate mock:

- timeout da intenção DDS: `0,2816 s` (limite `0,40 s`);
- `/clock` congelado com comandos ainda chegando: `0,4578 s` até diagnóstico
  e zero (limite `0,60 s`);
- E-stop até rodas/odom paradas: `0,0179 s` (limite `0,35 s`);
- perda da fonte até parada: `0,2583 s` (limite `0,40 s`);
- morte do processo safety até parada pelo timeout independente do controlador:
  `0,4979 s` (limite `0,65 s`).

No Gazebo Harmonic 8.15.0, os 12 movimentos passaram; o maior tempo de parada
observado no ensaio final foi `0,051 s`. O servidor Gazebo precisou de SIGTERM
durante o encerramento solicitado após o PASS; isso ocorreu depois do aceite e
não alterou as medições.

Resumos versionados:

- [DDS e autoridade](sprint10/dds-summary.json)
- [prioridade e fallback das fontes](sprint10/source-priority-summary.json)
- [heartbeat obrigatório](sprint10/heartbeat-summary.json)
- [watchdog de relógio simulado](sprint10/clock-watchdog-summary.json)
- [drivetrain mock](sprint10/mock-drivetrain-summary.json)
- [cadeia de navegação sintética](sprint10/navigation-chain-summary.json)
- [regressão A -> B -> A, 0 kg](sprint10/navigation-aba-0kg-regression.json)
- [regressão A -> B -> A, 20 kg](sprint10/navigation-aba-20kg-regression.json)
- [regressão de falhas do Nav2](sprint10/navigation-faults-regression.json)
- [manifesto do ensaio](sprint10/manifest.json)

## Regressão completa do Nav2 — 21 de outubro de 2026

Após instalar `robot_localization`, Nav2, `slam_toolbox` e `laser_filters`, o
gate integral de `test_navigation_runtime.py` passou em `355,23 s`: quatro
casos, nenhuma falha. As duas cargas completaram A -> B -> A, observaram
movimento lateral, mantiveram autoridades TF únicas, usaram exclusivamente
`command_safety` em `/cmd_vel/safe` e terminaram paradas.

| Carga | Máx. XY map | Máx. yaw map | Máx. XY world | Máx. yaw world |
|---:|---:|---:|---:|---:|
| 0 kg | 0,08136 m | 0,09596 rad | 0,07523 m | 0,09463 rad |
| 20 kg | 0,07645 m | 0,09093 rad | 0,10107 m | 0,08891 rad |

Todos ficaram abaixo dos limites de `0,15 m/rad` em map e `0,25 m` /
`0,15 rad` em world. O cenário de falhas confirmou cancelamento, recuperação
após perda de scan com parada em `0,244 s` simulados, obstáculo físico marcado
no costmap e parada, além de timeout de missão com gate desabilitado. O caso
sintético confirmou intenções inválidas, watchdog e relógio congelado.

## Decisão

Os critérios da Sprint 10 e a regressão integral da Sprint 9 foram atendidos
para os backends autorizados. A Sprint 11 pode compor perfis de bringup.
Escrita no hardware industrial continua bloqueada até as Sprints 12/13 e os
gates físicos de segurança.
