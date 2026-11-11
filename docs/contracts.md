# Contratos de Arquitetura ROS 2

**Versão:** 0.9
**Estado:** aprovado para a implementação inicial; integração do controlador
Mecanum revisada após a Sprint 2; cadeia de autoridade implementada na Sprint
10 em 25/09/2026; supervisão integrada pela Sprint 11 em 21/10/2026;
comissionamento somente leitura da Sprint 12 em 23/10/2026, sem aceite físico;
protótipo offline de tração da Sprint 13 em 26/10/2026, sem liberação de `real`.
Revisão da Sprint 14 em 28/10/2026: instrumentação offline de sensores,
sem aprovação de drivers, calibração ou TF físicos.
Revisão de 03/11/2026: contratos de instrumentação sintética de autonomia e
lease operacional de missão; gates físicos de 13/14/15 continuam pendentes.
Revisão aditiva de 06/11/2026: evidência temporal de decisão e captura passiva
local de simulação/fixture, sem nova autoridade de saúde, TF ou comando.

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
| `commissioning` | `false` | relógio do sistema; prazos monotônicos | nenhum; monitor somente leitura | Sprint 12, aceite offline |
| `real_sensors` | `false` | relógio do sistema | nenhum | Sprint 14 |
| `real` | `false` | relógio do sistema | backend industrial | Sprint 13+ |
| `hybrid` | declarado pelo launch | documentada por cenário | declarado pelo launch | posterior |

Um launch híbrido só é válido se declarar explicitamente fontes de `/clock`,
`scan`, `imu/data`, odometria, TF e comando. Não se misturam timestamps de
simulação e de relógio do sistema no mesmo grafo de estimação.

## Grafo de comando

No perfil de navegação simulado, a proteção específica do Nav2 continua antes
da autoridade geral. `sim_command_gate` exige relógio simulado, scan, TF,
localização e nós lifecycle válidos. Ele recebe `cmd_vel/nav_candidate` e
publica somente `cmd_vel/nav`; nunca publica a saída segura. O nó
`command_safety` faz a arbitragem final e é a única autoridade de
`cmd_vel/safe` em todos os perfis implementados.

`navigation/ready` é `std_msgs/Bool` confiável, transient-local, depth 1.
`navigation/set_enabled` controla apenas a fonte Nav2; não é E-stop. A parada
lógica latched e a habilitação da autoridade geral pertencem aos serviços de
`dgbot_safety`. O perfil integrado ainda é mono-robô e usa nomes globais;
namespaces multi-robô permanecem fora do baseline da Sprint 11. Execute
somente um perfil completo por domínio DDS; o bringup recusa autoridades
concorrentes.

```text
Nav2 -> smoother -> collision monitor -> sim_command_gate -> cmd_vel/nav --\
cmd_vel/teleop ---------------------------------------------------------+--> command_safety --> cmd_vel/safe
cmd_vel/test ----------------------------------------------------------/           ^
                                      validade + E-stop + watchdog + autoridade ---+
                                                                    │ remap
                                                                    ▼
                                             mecanum_drive_controller/reference
                                                                    │
                                                       interfaces das juntas
                                                                    ▼
                                                     backend mock | sim | real
```

A arbitragem e a barreira final foram mantidas no mesmo processo C++ para não
criar uma saída intermediária reutilizável ou uma janela entre mux e safety.
A proteção de colisão do Nav2 é encadeada antes de `cmd_vel/nav` e não cria
um caminho que contorne `command_safety`.

| Interface | Tipo | Produtor autorizado | Consumidor | QoS | Unidade/frame | Regra de validade |
|---|---|---|---|---|---|---|
| `cmd_vel/nav` | `geometry_msgs/msg/TwistStamped` | `dgbot_navigation` | `dgbot_safety` | confiável, depth 10 | m/s, rad/s; `header.frame_id=base_footprint` | expira em 0,30 s |
| `cmd_vel/teleop` | `geometry_msgs/msg/TwistStamped` | teleop aprovado | `dgbot_safety` | confiável, depth 10 | m/s, rad/s; `base_footprint` | expira em 0,25 s |
| `cmd_vel/test` | `geometry_msgs/msg/TwistStamped` | teste/validador isolado | `dgbot_safety` | confiável, depth 10 | m/s, rad/s; `base_footprint` | expira em 0,25 s; bloqueado por padrão |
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

Prioridades padrão: teste `300`, teleop `200`, navegação `100`. O perfil normal
bloqueia a fonte de teste. O limite lógico atual é `0,20 m/s` para a norma do
vetor planar e `0,50 rad/s` para yaw, com timeout adicional de chegada de
`0,35 s` no relógio monotônico. São baselines de software/simulação e não
limites certificados do AMR físico.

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

### Evidência temporal passiva — revisão aditiva de 06/11/2026

Os quatro componentes `dgbot_localization/*` em `diagnostics` passam a incluir
`decision_sequence`, `decision_ros_ns`, `decision_steady_ns`, `decision_healthy`,
`received_stamp_ns`, `received_stamp_syntax_valid`, `accepted_stamp_ns` e
`accepted_count` e `monitor_start_steady_ns`. Sequência é local ao processo e reinicia com o monitor;
os quatro estados do mesmo relatório compartilham a decisão. Contagem zero
indica nenhuma aquisição aceita. Stamp recebido inválido não vira aquisição
válida só por estar expresso numericamente. Esses campos não alteram o Bool,
critérios de saúde, limiares ou ordem de publicação existentes.

`timing_recorder` é um instrumento C++ opcional e finito de simulação/fixture:
assina relógio, stamps de entradas/TF, diagnósticos e prontidão e escreve JSONL
local. Não cria API de comando, saída de saúde, TF, service client de atuação
ou autorização física; não chama serviços. Seus parâmetros de tópicos e o
arquivo são explícitos; `real` e `use_sim_time=true` são recusados. A captura
usa wall timer/steady e observa `/clock` como dado, inclusive quando congela.

Bool de prontidão não tem stamp e pode ser retido por QoS. A observação
registra chegada local, não horário da decisão nem confirmação de parada.
Callbacks de Bool e DiagnosticArray podem chegar em ordens diferentes; o
analisador aceita contexto anterior/posterior sem inferir causa. Steady de
processos em hosts diferentes não deve ser subtraído como latência. Captura
limitada, perda DDS, carga do observador e ausência de footer são limitações
explícitas, nunca aceites físicos. Procedimento em
[instrumentação temporal](validation/localization.md#diagnóstico-passivo-e-correlação-temporal).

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

### Instrumentação offline da Sprint 14

O conjunto informado pelo responsável em 28/10/2026 é OLEI LR-1BS5H e
RealSense D455; manuais, versões, perfis, calibração e seleção final da IMU
continuam pendentes. A implementação inicial usa exclusivamente fixtures
identificadas, não abre dispositivos e não altera a autoridade TF física.

O monitor C++ `sensors_health_monitor` aceita somente `source_mode=fixture`
ou `replay`. Entradas e saídas ficam sob `/sensors/offline` ou
`/sensors/replay`, respectivamente, sem remapeamento para a API física:

| Interface relativa ao prefixo offline | Tipo | Regra |
|---|---|---|
| `scan`, `imu/data`, `camera/color/image_raw`, `camera/depth/image_rect_raw` | Tipos de sensor já definidos | SensorDataQoS; frame/perfil, conteúdo, aquisição e chegada validados; stamp inválido não renova validade |
| `camera/color/camera_info`, `camera/depth/camera_info` | `sensor_msgs/msg/CameraInfo` | Calibração persistente associada ao perfil; não expira apenas pela idade do stamp; mudança durante a sessão exige reinício explícito |
| `tf_static` | `tf2_msgs/msg/TFMessage` | Reliable/transient-local; árvore estática de fixture, sem `map`, `odom` ou rodas; autoridade concorrente é falha |
| `status` | `diagnostic_msgs/msg/DiagnosticArray` | Reliable/volatile, 10 Hz de parede; nomes `dgbot_sensors/{scan,imu,color,depth,color_calibration,depth_calibration,tf}`; inclui modo e `physical_release=false` |
| `health` | `std_srvs/srv/Trigger` | Consulta passiva; sucesso significa somente medidas offline utilizáveis no instante da consulta |

`fixture` usa relógio do sistema; `replay` usa relógio do bag em domínio
isolado, mantendo timeout de chegada monotônico. Perfil ausente/inválido e
modos físicos são recusados. Nenhuma saída publica `system/ready`, comandos,
odometria, joint states ou habilitação. O diagnóstico expira no consumidor;
não equivale a dispositivo fisicamente conectado ou safety certificado.

O perfil de teste contém frames `fixture_*`, intrínsecas e tolerâncias
**sintéticos**, que não são calibração nem limites do OLEI/D455. A API pública
física proposta `sensors/status`/`sensors/health`, a IMU nativa da câmera e a
divisão URDF/driver de TF permanecem condicionadas a 14A. `real_sensors`
continua recusado até os drivers e os gates necessários serem implementados.

### Árvore vigente do robô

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

### Instrumentação sintética da Sprint 15

O perfil offline de autonomia é exclusivo de `/autonomy/offline`, com tempo
de sistema (`use_sim_time=false`), domínio DDS local explícito e lock comum
ao bringup. Não instancia rodas, drivers, EKF, SLAM, Nav2 ou safety do robô.
Seus dados identificam `synthetic-autonomy-v1`, `synthetic-map-v1` e sessão
`synthetic-aba-v1`; não são medições/limites ou aprovação do AMR físico.

| Interface sob `/autonomy/offline` | Tipo | Semântica |
|---|---|---|
| `evidence` | `diagnostic_msgs/msg/DiagnosticArray` | Oito componentes sintéticos: `wheel_odometry`, `imu`, `ekf`, `scan`, `tf_local`, `tf_global`, `global_localization`, `lifecycle`; header carimbado e `hardware_id=synthetic-autonomy-v1`; cada componente contém somente `acquisition_ns`, inteiro decimal positivo no relógio ROS, e nível OK para medida utilizável |
| `mission/lease` | `diagnostic_msgs/msg/DiagnosticArray` | Um componente `dgbot_navigation/mission_lease`; mesmo hardware_id, header carimbado; message é `IDLE`, `WAITING`, `ACTIVE`, `COMPLETE`, `CANCELLED` ou `FAULT`; valores `sequence`, `goal_id`, `map_id`, `session_id` |
| `intent` / `approved_intent` | `geometry_msgs/msg/TwistStamped` | Intenção sintética/resultado do gate em `fixture_base`; m/s e rad/s; nunca remapear para comandos do robô. Saída não nula preserva stamp original |
| `ready`, `status`, `health` | `std_msgs/msg/Bool`, `DiagnosticArray`, `std_srvs/srv/Trigger` | Prontidão/diagnóstico/consulta exclusivos do ensaio; sempre `physical_release=false`, sem `/system/ready` |
| `set_enabled`, `reset` | `std_srvs/srv/SetBool`, `std_srvs/srv/Trigger` | Habilitação/reset apenas do gate sintético; partida desabilitada, falha travada e comando novo após habilitação/goal novo; nenhuma chamada a drive/safety |
| `navigate_to_pose` | `nav2_msgs/action/NavigateToPose` | Action de fixture em `fixture_map`, distinta da action global de navegação. Servidor sintético existe somente nos testes |
| `mission/start`, `mission/cancel` | `std_srvs/srv/Trigger` | Pedido explícito ao cliente C++ offline; sem missão automática ao lançar. Cancelamento é solicitação, não confirmação de parada |

`evidence`, `lease` e intenções usam reliable/volatile depth 10; `ready` usa
reliable/transient-local depth 1. Evidence é uma fixture de prontidão, não
substitui validação de dados brutos em um futuro gate físico. `goal_id` é o
UUID de 32 dígitos hex da action quando `ACTIVE`, vazio nos demais estados.
Sequência e stamp da lease devem avançar; sua origem deve permanecer no
mesmo publicador durante a sessão.
Os nomes de mapa/sessão são vinculados à política de fixture, não identidades
criptograficamente autenticadas. Esta é proteção cooperativa, não contra peers hostis.

Perda de aquisição, lease, produtor ou relógio enquanto habilitado trava o
gate; retorno de callbacks não rearma. Novo goal apaga a intenção anterior e
exige stamp posterior à transição. WAITING mantém saída zero; COMPLETE e
CANCELLED desabilitam, FAULT trava. Publicador concorrente/troca de origem
exige reiniciar a sessão. O cliente publica lease com prazo monotônico,
cancelamento finito e guarda contra resposta tardia de aceitação da action.
Uma action continuar ativa sem cliente não pode manter a saída do gate.

Gate/cliente `sim_command_gate`/`mission_runner` existentes mantêm seus guards
sim-only. A v0.9 não cria API física, não altera TF/URDF nem libera os perfis
reais. Tolerâncias físicas e adaptação de supervisor continuam nas revisões
e gates pendentes de 13/14/15.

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
| `safety/set_enabled` | `std_srvs/srv/SetBool` | `dgbot_safety` | habilitação operacional; sempre exige comando novo ao reabilitar |
| `safety/estop` | `std_msgs/msg/Bool` | intertravamento aprovado ou teste isolado | `true` trava; `false` apenas torna possível um reset explícito |
| `system/diagnostics` | `diagnostic_msgs/msg/DiagnosticArray` | `system_supervisor` | prontidão, motivo, modo/backend e estado dos controladores; reliable/transient-local depth 1 |
| `system/ready` | `std_msgs/msg/Bool` | `system_supervisor` | true após prontidão e habilitação; reliable/transient-local depth 1 |
| `system/health` | `std_srvs/srv/Trigger` | `system_supervisor` | consulta de prontidão, sem efeito em atuadores |
| `system/arm` | `std_srvs/srv/Trigger` | `system_supervisor` | aceita pedido com entradas saudáveis; habilitação confirmada em system/ready; comando novo obrigatório |
| `system/shutdown` | `std_srvs/srv/Trigger` | `system_supervisor` | aceita sequência de parada, desativação de controladores e encerramento; não é E-stop |

O bringup inicia safety desabilitado, não publica velocidades e permanece
mono-robô por domínio DDS. A composição e as transições de prontidão estão em
[Bringup e perfis](architecture/bringup.md). As APIs dos launches de domínio
permanecem disponíveis para testes isolados.

`safety/reset` não substitui reset físico, E-stop nem permissão do CLP. O
perfil futuro de hardware real deverá exigir heartbeat da entrada física; a
Sprint 10 valida apenas a camada lógica em DDS, mock e Gazebo.

## Comunicação industrial somente leitura

`plc_monitor` publica `diagnostics` (`diagnostic_msgs/msg/DiagnosticArray`,
reliable/volatile depth 10, 10 Hz de parede) para CLP e quatro drives.
`hardware/plc/health` (`std_srvs/srv/Trigger`) é consulta sem efeito: saúde
não significa permissão de movimento. `hardware/plc_mock/status` usa o mesmo
tipo de diagnóstico, exclusivo da bancada sintética. Nenhuma dessas interfaces
habilita safety, publica velocidades/TF/odometria ou representa entrada física
certificada. O consumidor deve verificar a idade do diagnóstico e as flags
de validade, não apenas reutilizar o último valor numérico.

Mapas, política temporal, isolamento e fronteira física estão em
[Comunicação industrial](architecture/industrial.md). Não há mapa físico
aprovado nem criação de interfaces customizadas nesta entrega.

## Tração — contrato de ensaio da Sprint 13

`dgbot_hardware/DgbotSystem` está disponível como plugin **apenas para ensaio
sintético TCP loopback**. Não altera a lista de perfis liberados pelo bringup.
A arquitetura de software mantém cinemática no controlador e quatro juntas
acopladas no backend; sua adoção no CLP real ainda depende de revisão conjunta.

| Interface | Tipo | Semântica no ensaio |
|---|---|---|
| `drive/set_enabled` | `std_srvs/srv/SetBool` | Solicita enable/inhibit; sucesso só com estado/ACK de aplicação confirmado, nunca por retorno de FC16. Não é E-stop nem libera `/system/ready` |
| `drive/status` | `diagnostic_msgs/msg/DiagnosticArray` | Estado latched, sessão, ACK, idade monotônica de aquisição e `physical_release=false`; reliable/volatile depth 10, 10 Hz |

Ativar lifecycle não habilita torque. `read()` usa estado medido por nome de
junta; `write()` recebe somente referências de juntas e não assina comandos
ROS. Perda de aquisição, comando novo ou confirmação não pode renovar a vida
de dados em cache. Falhas não geram reset de drive, reconexão/rearme automático
ou confirmação fictícia de parada. O publisher de diagnóstico permanece em
falha mesmo após `on_error`, até cleanup/shutdown ou reconfiguração explícita.

O supervisor físico futuro será o cliente operacional do enable, condicionado
a permissivos atuais, zero, heartbeat físico e confirmação de aplicação.
**Isso ainda não está implementado nem liberado:** a fixture isolada chama o
serviço para testar o protocolo. Não conectar esse serviço ao perfil sim/mock
como se fosse um permissivo físico. Wire contract, clocks, escalas, bloqueios e
pendências em [comunicação industrial](architecture/industrial.md#tração--protótipo-offline-da-sprint-13).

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
