# Navegação simulada — Sprints 9 e 10

Implementação em `src/autonomy/navigation` (`dgbot_navigation`), C++17 e
launchs Python. O aceite funcional está no relatório da Sprint 9 e a autoridade
final de comando foi integrada ao `dgbot_safety` na Sprint 10.
Não há driver industrial nem autorização de hardware.

## Composição e autoridades

```text
navigation_sim.launch.py
├── localization_sim → uma fábrica, rodas, sensores, EKF e monitor
├── laser_filters → /scan/slam (mesma máscara aprovada na Sprint 8)
├── map_server → raster factory_floor/sim-v001
├── AMCL Omni → map -> odom
├── NavFn A* + DWB holonômico + costmaps + BT + behaviors
├── velocity smoother + collision monitor
├── sim_command_gate C++ → /cmd_vel/nav
├── command_safety C++ → /cmd_vel/safe
└── mission_runner C++ (opt-in)
```

EKF continua único dono de `odom -> base_footprint`. SLAM não é iniciado.
AMCL usa scan e odometria via TF; Nav2 consome `/odometry/filtered` para
velocidades. Ground truth nunca alimenta AMCL/EKF/planner; apenas testes.
Nós oficiais são instanciados explicitamente, sem servidores de docking/route
não necessários ao escopo. Lifecycle manager configura/ativa automaticamente;
gate exige os nove servidores ativos, e a missão aguarda essa prontidão.

## Base holonômica e colisões

DWB amostra velocidades positivas/negativas em X/Y e rotação Z. Não usamos
`PreferForward` nem critics de alinhamento que anulem a lateralidade.
NavFn planeja em grade conhecida; região desconhecida não é transitável.
ObstacleFootprint verifica o polígono completo, não apenas o centro do robô.
Footprint comum: X +/-0,31 m e Y +/-0,335 m, padding 0,01 m. Cobre o chassi
de aproximadamente 0,60 m e o contato esférico lateral até 0,322 m. Esse
polígono é do simulador, não uma medição industrial do AMR.
Carga: 0–20 kg centrados, envelope 0,40 x 0,40 m já definido no modelo,
sem saliência. Massa não altera automaticamente o footprint. Carga deslocada,
saliente ou diferente exige configuração e gate próprios.

## Cadeia de comando

```text
controller/behaviors -> cmd_vel/nav_raw -> smoother -> cmd_vel/nav_smoothed
-> collision monitor -> cmd_vel/nav_candidate -> sim_command_gate
-> cmd_vel/nav -> command_safety -> cmd_vel/safe
```

Todos os comandos são TwistStamped. Frame corporal `base_footprint`.
Smoother limita aceleração/velocidade. Collision monitor usa scan vivo e
zona retangular de parada +/-0,50 x +/-0,52 m. Sua zona é provisória,
não distância de proteção física certificada.
O LiDAR possui campo nominal de 270 graus e auto-oclusões do modelo. A máscara
do chassi elimina retornos próprios, mas não recupera raios bloqueados nem
garante proteção lateral/traseira. O ensaio de obstáculo usa um alvo frontal
efetivamente observado; cobertura de proteção física continua pendente para o
comissionamento e a análise de risco.

O gate de navegação aceita exclusivamente backend sim e relógio simulado. Publica zero
sem intenção válida recente (0,25 s), scan recente (0,30 s), EKF saudável,
pose AMCL válida, TF atual e todos os lifecycle ativos. Também mede chegada
pelo relógio real (1 s) para detectar clock congelado. Não renova timestamps
de intenções antigas. Não há entradas de teleop/testes nem mux; só Nav2.
`navigation/set_enabled` desabilita persistentemente o gate; reativar não
reutiliza intenção anterior. Esse serviço não é E-stop físico ou latched
fault supervisor. `command_safety` arbitra fontes, valida timeout/frame/faixa,
aplica o latch lógico e é o único publisher de `cmd_vel/safe`. Não publicar
diretamente nesse tópico.

## Missão e coordenadas

Spawn world `(4,2,pi)` corresponde aproximadamente a map `(0,0,0)` do bundle.
O mapa não está alinhado numericamente ao world. Waypoints versionados:
A=(0,0,0), B=(-0,5;1,5;0), A=(0,0,0), frame map. Testes confirmam espaço
conhecido livre com 0,50 m de folga em torno das metas.
MissionRunner usa NavigateToPose, aguarda resultado de cada meta e pausa 1 s.
Timeouts de partida/meta/missão são relógio real, para cobrir simulação travada.
Perda de prontidão/falha/timeout cancela a meta e desabilita o gate. Sucesso
também desabilita, mantendo Gazebo/RViz disponíveis para inspeção.
Não há reinício automático ou retomada silenciosa de missão fracassada.
Cancelamento e timeout são solicitações explícitas do cliente. A morte abrupta
do processo cliente e falhas arbitrárias não estão certificadas por este gate;
a supervisão completa será implementada na cadeia de segurança.

## Referências oficiais consultadas

- [Nav2 Jazzy DWB](https://docs.nav2.org/jazzy/configuration_and_development/configuration_guide/controller_plugins/dwb_controller/).
- [Nav2 Jazzy AMCL](https://api.nav2.org/nav2-jazzy/html/amcl__node_8cpp_source.html).
- [TwistStamped no Nav2 Jazzy](https://api.nav2.org/nav2-jazzy/html/md_nav2_util_README.html).
- [Velocity smoother Jazzy](https://docs.nav2.org/jazzy/configuration_and_development/configuration_guide/core_servers/configuring_velocity_smoother/).
- [Collision monitor oficial](https://docs.nav2.org/jazzy/tutorials/general_tutorials/using_collision_monitor/using_collision_monitor/).

Configuração/composição próprias; algoritmos são plugins upstream instalados.
Parâmetros são baselines de simulação, não calibração física.

## Transição física planejada — Sprint 15

O [plano da Sprint 15](../sprints.md#sprint-15--localização-e-navegação-reais)
mantém os perfis simulados e seus guards intactos. `sim_command_gate` e
`mission_runner` não são entradas para hardware; trocar somente o relógio
ou remover sua recusa não implementa um perfil físico.

Está proposta a comparação NavFn versus Smac State Lattice com primitivas
omni para o footprint não circular, mantendo DWB como candidato de controle.
A escolha depende de benchmark, dimensões/carga medidas e cobertura aprovada,
não está aplicada ao `nav2_sim.yaml`. Gate físico, lease de missão e BT
restritivo exigem contratos próprios; nenhum alvo Make ou movimento físico
é liberado pelo planejamento.

## Instrumentação sintética — execução parcial de 15B

`autonomy_offline.launch.py` compõe `offline_navigation_guard` e
`offline_mission_runner`, C++17, exclusivamente em `/autonomy/offline`.
O gate inicia desabilitado; o cliente inicia em IDLE, publica lease e espera
pedido explícito. Só existe servidor de action nos testes. Não há Nav2,
controller manager, rodas ou safety do robô nessa composição.

O gate valida evidências sintéticas de aquisição, origem e lease vinculada
à sessão/mapa/UUID. Perda de entrada/intenção/lease trava a falha; retorno de
callbacks não rearma. Intenção anterior ao armamento/goal não é reaproveitada.
A saída `approved_intent` é sintética, nunca `/cmd_vel/nav` ou `/cmd_vel/safe`,
e não deve ser remapeada para movimento. `physical_release=false` permanece
no diagnóstico mesmo quando o gate de fixture está pronto.

A matriz de falhas da bancada inclui metas rejeitadas na primeira/segunda
etapa, action abortada, resultado com erro mesmo sob status `SUCCEEDED`,
servidor ausente na partida, prazos de meta/missão, aceitação/resultado tardios,
cancelamento recusado, prontidão falsa/congelada e reinício isolado do cliente.
Estados terminais não aceitam nova partida no mesmo processo. Reiniciar só o
cliente altera a origem da lease e não autoriza reset/rearme do gate antigo.

Os testes observam lease, saída sintética e pedidos/resultados de action em
`mission-events.json`, além dos logs dos processos. Servidor que recusa
cancelamento continua deliberadamente emitindo intenção para desafiar o gate.
Se o próprio gate estiver congelado, não pode publicar um zero novo: o ensaio
verifica o watchdog de prontidão do cliente e só observa saída zero após
retomar o processo. Nenhum desses eventos confirma parada física.

A comparação dos plugins instalados usa três mapas/casos hipotéticos, não o
footprint do AMR. Não muda a configuração simulada nem seleciona o planner
físico. Resultados, limites da amostragem geométrica e gates pendentes em
[validação de autonomia](../validation/autonomy.md).
