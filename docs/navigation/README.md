# Navegação

Este domínio contém a composição e os parâmetros do Nav2: planner, controller,
costmaps, behaviors, collision monitor, docking e behavior trees.

## Estado Atual

- `src/dgbot_navigation/launch/navigation.launch.py` é uma composição genérica
  e exige `use_sim_time` e `params_file` do perfil chamador.
- `src/dgbot_navigation/config/sim/nav2_params.yaml` configura o perfil de
  simulação.
- `dgbot_bringup/sim.launch.py` inicia Nav2 junto com Gazebo, EKF e SLAM.
- Correções de plugins para Jazzy foram validadas historicamente, mas a branch
  atual precisa ser reexecutada após instalar as dependências deste host.
- Perfis `real` e `hybrid`, behavior trees próprias e waypoints operacionais
  ainda não existem.

## Entradas e Saídas

Nav2 depende de `/map`, `/scan`, `/odom`, TF e relógio coerentes. O YAML atual
consome `/odom`, embora o EKF publique `/odometry/filtered`; essa escolha ainda
não é contrato final. A saída passa pelo collision monitor para `/cmd_vel`, mas
não existe ainda um safety gate industrial depois dela.

## Diagnóstico Rápido

```bash
ros2 lifecycle get /bt_navigator
ros2 lifecycle get /controller_server
ros2 lifecycle get /planner_server
ros2 lifecycle get /collision_monitor
ros2 action info /navigate_to_pose
ros2 topic info --verbose /global_costmap/costmap
ros2 topic info --verbose /cmd_vel
```

Antes de mexer em planner/controller, verifique `/clock`, `/scan`, `/odom`,
`/map` e a cadeia `map -> odom -> base_footprint`. A
[referência de terminal](../development/terminal_reference.md) contém a ordem
de diagnóstico e comandos adicionais.

## Critérios Para Revalidar a Simulação

- todos os lifecycle nodes esperados ficam `active`;
- não há produtores concorrentes de comando ou TF;
- costmaps atualizam sem obstáculos fantasma;
- uma meta A → B → A termina repetidamente dentro da tolerância definida;
- cancelamento, perda de scan e timeout levam a parada;
- bag, commit e parâmetros do ensaio ficam registrados.

Enviar metas movimenta o robô. Isso só deve ocorrer em um domínio de simulação
isolado, sem backend físico conectado.

## Relatórios

- [Nav2 pós-reorganização](nav2_pause_report_2026-05-27.md): histórico do
  gargalo no `bt_navigator`; não é o status vivo.
- [Troubleshooting Nav2 Jazzy](../troubleshooting/nav2_jazzy_bt_docking.md):
  correção do `bt_navigator` e do `docking_server` no Jazzy.
- [Parede invisível nos costmaps](../troubleshooting/nav2_invisible_wall_pending.md):
  investigação ainda pendente.
