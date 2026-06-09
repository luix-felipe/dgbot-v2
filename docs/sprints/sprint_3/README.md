# Sprint 3 — SLAM 2D + Nav2 Base

## Objetivo

Permitir mapeamento e navegacao basica.

## Estado

Em validacao final.

## Escopo Tecnico

- SLAM Toolbox.
- Geracao de mapa.
- Nav2.
- Planner.
- Controller server.
- Costmaps.

## Entregas

- `/map`
- `map -> odom`
- `save_map`
- Navegacao inicial.

## Criterios de Aceite

- Loop closure funcional.
- Mapa consistente.
- Navegacao simples A -> B.

## Bloqueadores Resolvidos

- `/scan` invalido.
- Ausencia de publisher Gazebo.
- Fixed Frame incorreto no RViz.
- `bt_navigator` com `ComputePathToPose` duplicado no Jazzy.
- `docking_server` sem `dock_plugins` no `nav2_params.yaml`.

## Proximos Passos

- Validar AMCL.
- Validar recovery behaviors.
- Salvar `factory_floor`.

## Observacao

O bringup do Nav2 em Jazzy foi destravado em 2026-06-09. A correcao esta
documentada em:

```text
docs/troubleshooting/nav2_jazzy_bt_docking.md
```
