# Sprint 3 — SLAM 2D + Nav2 Base

## Objetivo

Permitir mapeamento e navegacao basica.

## Estado

Concluida com pendencias controladas.

## Escopo Tecnico

- SLAM Toolbox.
- Geracao de mapa.
- Nav2.
- Planner.
- Controller server.
- Costmaps.

## Entregas

- `/map`.
- `map -> odom`.
- `save_map`.
- Mapa inicial `factory_floor` salvo em `maps/factory_floor.yaml` e
  `maps/factory_floor.pgm`.
- Navegacao inicial A -> B pelo RViz.
- Action `/navigate_to_pose` ativa.
- Comandos de navegacao publicados em `/cmd_vel_nav` e `/cmd_vel`.

## Criterios de Aceite

- SLAM publicando `/map`.
- LiDAR simulado publicando `/scan` com ranges validos.
- Lifecycle principal do Nav2 ativo.
- `/navigate_to_pose` disponivel com servidor em `/bt_navigator`.
- Mapa inicial salvo.
- Navegacao simples A -> B aceita pelo RViz e executada pelo robo.

## Bloqueadores Resolvidos

- `/scan` invalido.
- Ausencia de publisher Gazebo.
- Fixed Frame incorreto no RViz.
- `bt_navigator` com `ComputePathToPose` duplicado no Jazzy.
- `docking_server` sem `dock_plugins` no `nav2_params.yaml`.

## Proximos Passos

- Mover validacao precisa do controle das rodas para Sprint 4.
- Investigar parede invisivel nos costmaps depois da validacao da base mecanum.
- Validar AMCL quando houver mapa definitivo.
- Validar recovery behaviors em um ciclo posterior.
- Refinar mapa `factory_floor` quando o mundo e o controle estiverem estaveis.

## Validacao de Fechamento

Data: 2026-06-23.

Evidencias observadas:

- `/controller_server`: `active [3]`.
- `/planner_server`: `active [3]`.
- `/behavior_server`: `active [3]`.
- `/collision_monitor`: `active [3]`.
- `/docking_server`: `active [3]`.
- `/bt_navigator` presente em `ros2 node list`.
- `/navigate_to_pose` com servidor em `/bt_navigator`.
- `/map_metadata` publicado.
- `/scan` publicado com ranges validos.
- Mapa salvo em `maps/factory_floor.yaml`.
- Goal no RViz executado com movimento do robo melhor que no teste anterior.

Pendencias nao bloqueantes:

- pequenas inversoes ou resposta mecanum ainda precisam de teste automatico;
- possivel parede invisivel nos costmaps registrada em troubleshooting;
- mapa `factory_floor` ainda e inicial, nao definitivo.

## Observacao

O bringup do Nav2 em Jazzy foi destravado em 2026-06-09. A correcao esta
documentada em:

```text
docs/troubleshooting/nav2_jazzy_bt_docking.md
```

Tambem existe uma pendencia observada durante os primeiros testes de navegacao:

```text
docs/troubleshooting/nav2_invisible_wall_pending.md
```
