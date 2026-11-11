# DGBOT Navigation — Sprint 9

Além da navegação simulada, contém instrumentação C++ de autonomia/lease
**exclusivamente sintética** da Sprint 15. Comandos e limites:
[validação central de autonomia](../../../docs/validation/autonomy.md).

Perfil **exclusivo de simulação** com AMCL Omni, NavFn A*, DWB holonômico,
costmaps, BT de replanning/recovery, velocity smoother e collision monitor.
O EKF continua dono de `odom -> base_footprint`; AMCL é dono de `map -> odom`.
Não iniciar SLAM, map server ou outro launch completo em paralelo.

```bash
ros2 launch dgbot_navigation navigation_sim.launch.py
# Atenção: este segundo perfil movimenta automaticamente o robô simulado.
ros2 launch dgbot_navigation mission_sim.launch.py
```

O spawn padrão `(4,2,pi)` em world corresponde aproximadamente a `(0,0,0)`
no mapa aprovado. Alterar spawn requer informar também `initial_pose_x/y/yaw`
no frame map. Waypoints A/B/A estão em `config/mission.yaml`.
`run_mission=false` é o padrão do perfil interativo; a missão é opt-in.

Comando: Nav2 -> `/cmd_vel/nav_raw` -> smoother -> `/cmd_vel/nav_smoothed`
-> collision monitor -> `/cmd_vel/nav_candidate` -> `sim_command_gate`
-> `/cmd_vel/nav` -> `command_safety` -> `/cmd_vel/safe`.
Gate C++ exige tempo simulado, scan vivo, EKF saudável, pose AMCL válida,
TF atual e intenção temporizada. `/navigation/set_enabled` desabilita a saída;
reabilitar exige uma intenção nova. Missão cancela e desabilita ao falhar,
expirar ou perder prontidão; também desabilita ao terminar normalmente.
Para novas metas após a missão:

```bash
ros2 service call /navigation/set_enabled std_srvs/srv/SetBool '{data: true}'
```

O gate continua sendo uma barreira específica da navegação. A arbitragem,
watchdog, E-stop lógico e autoridade exclusiva são do `dgbot_safety`.
Não usar no AMR físico. Carga permitida neste perfil: estimativa centrada de
0 a 20 kg sem ultrapassar o footprint; outras cargas exigem novo aceite.
Mapa parcial: planner não atravessa região desconhecida. O footprint cobre
o envelope das colisões esféricas; não é medição do footprint físico.

Build/testes: `colcon build --symlink-install`, `colcon test`.
Gate dinâmico opt-in: `validation/test_navigation_runtime.py`.
Arquitetura e critérios: `docs/architecture/navigation.md` e
`docs/validation/navigation.md`, a partir da raiz do workspace.
