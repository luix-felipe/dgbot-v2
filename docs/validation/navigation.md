# Validação da navegação — Sprint 9

Somente simulação. Não iniciar outros perfis completos em paralelo.
Aceite: relatório [sprint9-report.md](sprint9-report.md).

## Operação

```bash
cd ~/dgbot-v2
source /opt/ros/jazzy/setup.bash
colcon build --symlink-install
source install/setup.bash
ros2 launch dgbot_navigation navigation_sim.launch.py
```

Perfil interativo não movimenta sem metas. RViz mostra mapa aprovado,
costmaps global/local, footprint, scan mascarado e caminho planejado.
Ferramenta 2D Goal Pose envia uma meta; 2D Pose Estimate redefine o prior AMCL.
Spawn/initial_pose devem usar respectivamente world/map, não o mesmo número.

```bash
# Movimento automático somente no Gazebo, após prontidão.
ros2 launch dgbot_navigation mission_sim.launch.py
# Alternativa equivalente, permite arquivos explícitos e carga:
ros2 launch dgbot_navigation navigation_sim.launch.py run_mission:=true payload_mass:=20.0
# Servidor sem janelas; sensores ainda exigem renderização.
ros2 launch dgbot_navigation navigation_sim.launch.py gui:=false headless:=true launch_rviz:=false
```

Inspecionar em outro terminal com ambos os setups carregados:

```bash
ros2 topic echo /navigation/ready --once
ros2 topic echo /navigation/mission_status
ros2 lifecycle get /amcl
ros2 lifecycle get /bt_navigator
ros2 run tf2_ros tf2_echo map base_footprint
ros2 topic echo /cmd_vel/safe --once
# Bloqueia somente a fonte Nav2; não é E-stop e não cancela uma meta interativa.
ros2 service call /navigation/set_enabled std_srvs/srv/SetBool '{data: false}'
ros2 topic echo /safety/status
# E-stop lógico latched; não substitui o dispositivo físico.
ros2 topic pub --once --qos-durability transient_local \
  /safety/estop std_msgs/msg/Bool '{data: true}'
```

Ao concluir/falhar, a missão desabilita o gate. Para uma nova missão, reiniciar
o perfil. Para metas interativas posteriores, reabilitar explicitamente após
confirmar ausência de meta antiga ativa:

```bash
ros2 service call /navigation/set_enabled std_srvs/srv/SetBool '{data: true}'
```

Depois de desativar a entrada lógica de E-stop, a autoridade final ainda exige
reset explícito e uma intenção nova:

```bash
ros2 topic pub --once --qos-durability transient_local \
  /safety/estop std_msgs/msg/Bool '{data: false}'
ros2 service call /safety/reset std_srvs/srv/Trigger '{}'
```

Cancelamento interativo pode ser feito pelo serviço padrão de action:

```bash
ros2 service call /navigate_to_pose/_action/cancel_goal action_msgs/srv/CancelGoal '{}'
```

## Critérios definidos antes do aceite

| Verificação | Tolerância |
|---|---|
| Partida automática | Nove servidores lifecycle ACTIVE; nenhuma intervenção |
| A -> B -> A | Três resultados SUCCEEDED por execução, 0 e +20 kg |
| Erro de meta medido em map | XY <= 0,15 m; yaw <= 0,15 rad |
| Erro de meta relativo ao Gazebo/world | XY <= 0,25 m; yaw <= 0,15 rad |
| Autoridades TF | Uma por map->odom e odom->base_footprint |
| Movimento holonômico | Comando lateral não zero observado |
| Scan perdido durante movimento | Comando zero e chassi parado <= 0,65 s simulados |
| Cancelamento | Action CANCELED; comando zero e parada verificados |
| Obstáculo real Gazebo | Marcado no costmap; parada; deriva <= 0,03 m em 3 s |
| Timeout de missão/meta | Falha finita, cancelamento e gate desabilitado |
| Intenção vencida no teste isolado | Comando zero <= 0,35 s simulados |
| Intenção inválida | Frame incorreto, NaN, excesso, passada/futura rejeitados |
| Clock congelado | Zero/prontidão falsa pelo timeout real de chegada |

Footprint cobre chassi e contatos laterais simulados. Metas precisam de área
livre conhecida. Scan usado é o mascarado para evitar obstáculos do próprio
chassi. Observar RViz é útil, mas screenshot não substitui métricas/grade.
Não aceitar o projeto apenas porque lifecycle está ACTIVE.

## Reprodução automática

```bash
colcon test
colcon test-result --verbose
export DGBOT_VALIDATION_DIR="$PWD/log/validation/sprint9_$(date +%Y%m%d_%H%M%S)"
PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -p no:cacheprovider -q -s -x \
  src/autonomy/navigation/validation/test_navigation_runtime.py
```

Gate é opt-in, não incluído no colcon padrão. Pode ser registrado com
`-DDGBOT_ENABLE_NAVIGATION_TESTS=ON` no build desse pacote. Precisa de DDS/Gazebo
sockets e renderização. Domínio DDS e partição Gazebo exclusivos; recusa
domínio ocupado, encerra somente grupos próprios e preserva summary/logs.
Probe Python é orquestração finita de testes; produção própria permanece C++.
O teste do gate com fontes sintéticas é distinto dos ensaios físicos Gazebo.

Esses gates não certificam safety industrial, resistência a toda falha,
escorregamento real, cobertura completa do mapa ou operação do AMR físico.
O obstáculo de aceite é uma caixa frontal visível no scan. Auto-oclusões e
regiões fora do campo do LiDAR continuam sem cobertura certificada.
