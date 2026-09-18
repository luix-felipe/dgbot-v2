# Contratos de Arquitetura ROS 2

**Versão:** 0.3
**Estado:** aprovado para a implementação inicial; integração do controlador
Mecanum revisada após a Sprint 2; exceção de ensaio da Sprint 9 registrada
em 18/09/2026.

Este documento define os contratos entre os pacotes do DGBOT-V2 antes da
implementação de simulação, controle ou hardware real. Ele especifica a API
alvo; a sua existência não significa que os tópicos ou serviços já estejam em
execução.

Todos os nomes são relativos ao namespace do robô. Em uma instalação de robô
único, `cmd_vel/safe`, por exemplo, resolve para `/cmd_vel/safe`; uma futura
instalação multi-robô poderá usar o namespace `/<robot_name>` sem renomear a
API interna.

## Princípios obrigatórios

- Uma transformação dinâmica possui uma única autoridade em cada perfil.
- A cadeia de movimento possui uma única entrada externa: `cmd_vel/safe`,
  remapeada para a entrada do controlador selecionado.
- O backend de hardware recebe somente comandos de juntas do `ros2_control`;
  não assina tópicos de intenção de movimento.
- Nenhum produtor de intenção — Nav2, teleop ou teste — publica no backend.
- Simulação, hardware e perfis híbridos preservam o significado da API; muda
  apenas o produtor físico e a configuração declarada pelo bringup.
- Valores sem timestamp, frame, unidade ou política de falha definida não são
  contratos válidos.
- A ausência de comando ou de estado necessário resulta em parada segura no
  backend aplicável; nenhum consumidor deve reutilizar o último comando sem
  limite temporal.

## Perfis e tempo

| Perfil | `use_sim_time` | Fonte de tempo | Atuadores | Situação |
|---|---:|---|---|---|
| `description` | `false` | relógio do sistema | nenhum | Sprint 2 |
| `mock` | `false` | relógio do sistema | loopback `ros2_control`, sem física | Sprint 4+ |
| `sim` | `true` | `/clock` do Gazebo | `gz_ros2_control`, com física | Sprint 3+ |
| `real_sensors` | `false` | relógio do sistema | nenhum | Sprint 14 |
| `real` | `false` | relógio do sistema | backend industrial | Sprint 13+ |
| `hybrid` | declarado pelo launch | documentada por cenário | declarado pelo launch | posterior |

Um launch híbrido só é válido se declarar explicitamente fontes de `/clock`,
`scan`, `imu/data`, odometria, TF e comando. Não se misturam timestamps de
simulação e de relógio do sistema no mesmo grafo de estimação.

## Grafo de comando

### Exceção limitada de ensaio — Sprint 9

No perfil `dgbot_navigation/navigation_sim.launch.py`, exclusivamente Gazebo,
Nav2/behaviors publicam `cmd_vel/nav_raw`, smoother publica
`cmd_vel/nav_smoothed`, collision monitor publica `cmd_vel/nav` e o gate C++
temporário `sim_command_gate` é o único produtor de `cmd_vel/safe`.
Ele exige relógio simulado, entradas/TF válidos e lifecycle ativo; publica
zero em perda de prontidão/intenção. `navigation/ready` é Bool confiável,
transient-local, depth 1. `navigation/mission_status` é String confiável,
transient-local, depth 1, com progresso/resultado do cliente finito de missão.
`navigation/set_enabled` é SetBool: desabilita a saída até reativação explícita,
que exige intenção nova; não é E-stop nem arbitragem multi-fonte.
O cliente de missão usa `navigate_to_pose`, cancela e desabilita em falha ou
timeout e também desabilita ao concluir.

Essa exceção não altera a cadeia final abaixo: a Sprint 10 deve substituir
o gate pelo mux/safety aprovados. Não iniciar teleop/testes em paralelo,
publicar direto em `cmd_vel/safe` ou selecionar hardware real nesse perfil.
Footprint, zona de parada e limites atuais são baselines simulados.
O perfil integrado atual é mono-robô e usa nomes globais, como os perfis
EKF/SLAM anteriores. Namespace multi-robô ainda não é suportado nem validado;
a API relativa acima continua sendo o alvo do bringup da Sprint 11.

```text
cmd_vel/nav ----\
cmd_vel/teleop ---+--> command_mux --> cmd_vel/selected --> safety --> cmd_vel/safe
cmd_vel/test ----/                              ^                    |
                    estado do hardware + E-stop + timeout -----------+
                                                                    │ remap
                                                                    ▼
                                             mecanum_drive_controller/reference
                                                                    │
                                                       interfaces das juntas
                                                                    ▼
                                                     backend mock | sim | real
```

A lógica de colisão, quando existir, integra a política do `dgbot_safety` ou é
encadeada internamente a ele; ela não cria um caminho que contorne o safety.
Em uma fase sem mapa/costmap, ela não é ativada, mas `command_mux` e `safety`
continuam obrigatórios. A Sprint 10 implementará esta cadeia; os nomes ficam
reservados desde já.

| Interface | Tipo | Produtor autorizado | Consumidor | QoS | Unidade/frame | Regra de validade |
|---|---|---|---|---|---|---|
| `cmd_vel/nav` | `geometry_msgs/msg/TwistStamped` | `dgbot_navigation` | `command_mux` | confiável, depth 10 | m/s, rad/s; `header.frame_id=base_footprint` | expira no timeout da fonte |
| `cmd_vel/teleop` | `geometry_msgs/msg/TwistStamped` | teleop aprovado | `command_mux` | confiável, depth 10 | m/s, rad/s; `base_footprint` | expira no timeout da fonte |
| `cmd_vel/test` | `geometry_msgs/msg/TwistStamped` | teste/validador isolado | `command_mux` | confiável, depth 10 | m/s, rad/s; `base_footprint` | proibido fora do perfil de teste |
| `cmd_vel/selected` | `geometry_msgs/msg/TwistStamped` | `command_mux` | `dgbot_safety` | confiável, depth 10 | m/s, rad/s; `base_footprint` | possui fonte e timeout rastreáveis |
| `cmd_vel/safe` | `geometry_msgs/msg/TwistStamped` | `dgbot_safety` | `mecanum_drive_controller/reference` e entrada de predição do EKF, por remaps explícitos | confiável, depth 10 | m/s, rad/s; `base_footprint` | única entrada externa do controlador; zero em falha |

O `header.stamp` é obrigatório em todos os comandos. `header.frame_id` é
`base_footprint`; vetores lineares usam eixo `x` para frente, `y` para a esquerda e
vetor angular `z` positivo no sentido anti-horário. Os demais componentes de
`Twist` são zero nesta plataforma planar.

`mecanum_drive_controller` é o nome da instância prevista do tipo
`mecanum_drive_controller/MecanumDriveController`. O controlador escreve nas
interfaces `velocity` das quatro juntas; o backend selecionado não recebe
`cmd_vel`. Sua saída `mecanum_drive_controller/odometry` é remapeada para
`odom/raw`. A política completa está em
[Backends de Movimento e Controlador Mecanum](architecture/backends.md).

O timeout, a prioridade entre fontes e os limites de velocidade/aceleração são
parâmetros do `command_mux` e do `dgbot_safety`, a serem aprovados na Sprint
10. Esta Sprint não define valores físicos porque eles dependem da medição e da
cadeia de segurança do AMR.

## Estado de movimento e juntas

| Interface | Tipo | Produtor autorizado | Consumidores | QoS | Frame/unidade |
|---|---|---|---|---|---|
| `joint_states` | `sensor_msgs/msg/JointState` | `dgbot_hardware` ou simulador | `robot_state_publisher`, diagnóstico | confiável, depth 10 | rad, rad/s, N·m; nomes do URDF |
| `odom/raw` | `nav_msgs/msg/Odometry` | backend de rodas/simulador | `dgbot_localization`, testes | confiável, depth 10 | `odom` → `base_footprint`; m, m/s, rad/s |
| `odometry/filtered` | `nav_msgs/msg/Odometry` | EKF | Nav2, diagnóstico | confiável, depth 10 | `odom` → `base_footprint`; m, m/s, rad/s |
| `localization/healthy` | `std_msgs/msg/Bool` | `localization_health_monitor` | diagnóstico; futuro safety/Nav2 | confiável, transient-local, depth 1 | false até entradas, saída e TF estarem válidos/recentes e sem autoridades concorrentes |
| `drive/status` | `diagnostic_msgs/msg/DiagnosticArray` | `dgbot_hardware` | safety, cloud, RViz/CLI | confiável, depth 10 | sem frame; chaves, níveis e texto padronizados |

`odom/raw` é a odometria de rodas, sem fusão. O perfil da Sprint 7 já publica
`odometry/filtered`, que será a entrada do Nav2; o perfil de movimento básico pode consumir
somente `odom/raw`. O bringup deve declarar essa escolha, nunca remapear um
dos tópicos silenciosamente para o outro.

## Sensores

| Interface | Tipo | Produtor autorizado | Consumidores | QoS | Frame/unidade |
|---|---|---|---|---|---|
| `scan` | `sensor_msgs/msg/LaserScan` | `dgbot_sensors` ou bridge simulado | SLAM, Nav2, RViz | `sensor_data`, depth 5 | `laser_frame`; rad, m, s |
| `imu/data` | `sensor_msgs/msg/Imu` | `dgbot_sensors` ou bridge simulado | EKF | `sensor_data`, depth 5 | `imu_link`; m/s², rad/s, orientação |
| `camera/color/image_raw` | `sensor_msgs/msg/Image` | `dgbot_sensors` ou driver de câmera | RViz/percepção | `sensor_data`, depth 5 | frame óptico da câmera |
| `camera/depth/image_rect_raw` | `sensor_msgs/msg/Image` | `dgbot_sensors` ou driver de câmera | RViz/percepção | `sensor_data`, depth 5 | frame óptico da câmera |
| `camera/depth/points` | `sensor_msgs/msg/PointCloud2` | `dgbot_sensors` ou driver de câmera | RViz/percepção | `sensor_data`, depth 5 | frame óptico da câmera |
| `camera/color/camera_info` | `sensor_msgs/msg/CameraInfo` | `dgbot_sensors` ou driver de câmera | percepção | `sensor_data`, depth 5 | frame óptico da câmera |

Nomes de câmera podem ser remapeados dentro do launch do driver, mas o
contrato exposto pelo DGBOT deve manter esses nomes. A implantação física só
fixará frequência, resolução, QoS final e autoridade TF após medição e
calibração na Sprint 14.

No perfil simulado, a carcaça invertida do LiDAR fica em `lidar_mount_link`,
enquanto `laser_frame` mantém eixos REP-103. Os frames
`camera_{color,depth}_optical_frame` existem e são coincidentes no baseline. O
sensor RGB-D do Gazebo fornece um único frame de saída, portanto os quatro
streams simulados usam `camera_color_optical_frame`. O driver físico deverá
publicar os frames calibrados sem duplicar as transformações do URDF.

## TF e modelo

```text
map → odom → base_footprint → base_link
                                  ├── lidar_mount_link → laser_frame
                                  ├── imu_link
                                  ├── camera_link
                                  │     ├── camera_color_frame → camera_color_optical_frame
                                  │     └── camera_depth_frame → camera_depth_optical_frame
                                  └── {front,rear}_{left,right}_wheel
```

| Transformação | Autoridade por perfil | Regra |
|---|---|---|
| `map → odom` | SLAM durante mapeamento; localizador durante operação em mapa | SLAM e localizador nunca publicam ao mesmo tempo |
| `odom → base_footprint` | rodas nos perfis básicos; EKF no perfil `dgbot_localization` | uma fonte por launch; o controlador recebe `enable_odom_tf:=false` com EKF |
| `base_footprint → base_link` | `robot_state_publisher` | fixa, definida pelo URDF |
| `base_link →` sensores | `robot_state_publisher` | fixa, após medida física; drivers não podem duplicar |
| `base_link →` rodas | `robot_state_publisher` a partir de `joint_states` | juntas contínuas das rodas |

`tf` usa a QoS dinâmica padrão do `tf2_ros`; `tf_static` é confiável,
`transient_local`, depth 1. Todo `header.frame_id`, `child_frame_id` e frame de
sensor precisa existir nessa árvore durante a execução.

## Autonomia e mapas

O perfil `mapping_sim.launch.py` da Sprint 8 implementa a composição proposta
abaixo, validada em simulação: SLAM é o único produtor de `map` e `map -> odom`;
EKF mantém `odom -> base_footprint`. Não rodar map server ou AMCL concorrentes.
O filtro oficial `laser_filters` publica `/scan/slam` (LaserScan, laser_frame,
reliable/volátil), removendo apenas retornos no envelope configurado do próprio
robô; `/scan` bruto permanece inalterado. SLAM usa esse tópico filtrado.
`/slam_toolbox/serialize_map` usa `slam_toolbox/srv/SerializePoseGraph` para
exportar grafo; YAML/PGM são salvos pelo map saver oficial. O reload isolado
`saved_map.launch.py` substitui o produtor de `/map`, mas não produz TF/pose.
Artefatos e regras de aprovação: [mapeamento](architecture/mapping.md).

| Interface | Tipo | Produtor autorizado | Consumidores | QoS | Frame/unidade |
|---|---|---|---|---|---|
| `map` | `nav_msgs/msg/OccupancyGrid` | SLAM ou servidor de mapa | Nav2, RViz | confiável, `transient_local`, depth 1 | `map`; m por célula |
| `navigate_to_pose` | `nav2_msgs/action/NavigateToPose` | cliente de missão/RViz | `bt_navigator` | action padrão | pose no frame `map` |
| `slam_toolbox/save_map` | serviço do SLAM Toolbox | operador/automação | SLAM Toolbox | serviço padrão | caminho e nome validados pelo launch |

`navigate_to_pose` só está disponível a partir da Sprint 9. Os nomes de ação e
serviço pertencem aos pacotes externos e não justificam interfaces próprias.

## Segurança, operação e diagnóstico

| Interface | Tipo | Dono | Uso |
|---|---|---|---|
| `safety/status` | `diagnostic_msgs/msg/DiagnosticArray` | `dgbot_safety` | estado de armamento, timeout, fonte selecionada, E-stop e motivo da parada |
| `safety/reset` | `std_srvs/srv/Trigger` | `dgbot_safety` | solicita reset lógico; só tem sucesso em condição física segura |
| `system/diagnostics` | `diagnostic_msgs/msg/DiagnosticArray` | agregador de diagnósticos | observabilidade local e cloud |
| `system/health` | `std_srvs/srv/Trigger` | bringup/diagnóstico | verificação sem efeito em atuadores |

`safety/reset` não substitui reset físico, E-stop nem permissão do CLP. A sua
implementação permanece para a Sprint 10, com testes de falha e registro de
auditoria.

## Decisão sobre `dgbot_interfaces`

**Decisão:** não criar o pacote `dgbot_interfaces` nesta sprint.

Os contratos definidos usam mensagens, serviços e actions padronizados do ROS
2. Criar mensagens próprias agora duplicaria semânticas existentes e congelaria
uma API antes de confirmar o CLP, os drives e a política de safety.

Uma interface customizada só pode ser proposta se todas as condições abaixo
forem atendidas:

1. `geometry_msgs`, `nav_msgs`, `sensor_msgs`, `diagnostic_msgs`, `std_srvs`
   e actions/serviços dos pacotes de domínio não representarem o contrato;
2. o novo tipo tiver campos, unidade, faixa, versão e política de
   compatibilidade definidos;
3. houver pelo menos dois consumidores ou uma necessidade de fronteira estável;
4. a proposta for adicionada a este documento e revisada antes da criação do
   pacote.

O diretório `src/system/interfaces` permanece reservado, sem `package.xml`.

## Mudanças de contrato

Uma mudança incompatível inclui renomear tópico/frame, mudar tipo, unidade,
semântica, autoridade TF ou política de falha. Antes de aplicá-la:

1. atualizar este documento e a sprint afetada;
2. listar produtores e consumidores impactados;
3. criar teste ou ensaio de compatibilidade;
4. remover a API antiga somente depois da migração declarada.

## Aceite da Sprint 1

- Os contratos de comando, movimento, sensores, TF, autonomia e diagnóstico
  possuem tipo, produtor, consumidor, QoS, frame/unidade e regra de validade.
- A cadeia de comando tem uma única saída para o backend.
- Não há necessidade comprovada de interfaces customizadas.
- `dgbot_interfaces` continua apenas como diretório reservado.

Com estes critérios atendidos, a Sprint 2 pode revisar o URDF contra os nomes
de frames, juntas e recursos definidos aqui.
