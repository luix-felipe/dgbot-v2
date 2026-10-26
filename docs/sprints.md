# Planejamento das Sprints

Este é o backlog executável da nova implementação do DGBOT-V2, iniciada em
23 de julho de 2026. Ele substitui a antiga estrutura com um diretório e um
`README.md` para cada sprint.

Resultados da implementação anterior são tratados como aprendizado técnico.
Depois do reset, nenhuma funcionalidade antiga é considerada pronta sem nova
implementação e nova evidência.

## Fluxo de entrega

```text
SITL ──> simulação integrada ──> bancada/HIL ──> hardware real ──> operação
              │                       │                │
              └──────── safety e evidências em todas as transições ────────┘
```

## Estados

| Estado | Significado |
|---|---|
| `Concluída` | Critérios de saída atendidos e evidências registradas |
| `Em andamento` | Trabalho ativo dentro do escopo da sprint |
| `Em validação` | Implementação disponível, mas gate de aceitação ainda não aprovado |
| `Bloqueada` | Existe uma dependência externa identificada |
| `Planejada` | Escopo definido, execução ainda não iniciada |

Uma sprint antiga marcada como concluída não transfere esse estado para a base
nova.

## Definição de pronto

Toda sprint deve:

1. compilar em workspace limpo;
2. possuir testes automatizados proporcionais ao risco;
3. documentar entradas, saídas, parâmetros, tópicos e frames afetados;
4. definir métricas e tolerâncias antes do ensaio de aceite;
5. registrar comandos, versões e evidências suficientes para reprodução;
6. não introduzir publicação concorrente de TF ou comandos;
7. atualizar o estado e as pendências neste arquivo.

Falha de rede, processo, sensor ou comando deve ter comportamento explícito.
Funcionalidade real só avança depois de passar pelos gates de segurança
aplicáveis.

## Visão geral

| Sprint | Resultado principal | Dependência | Estado |
|---:|---|---|---|
| 0 | Infraestrutura reproduzível | — | Concluída |
| 1 | Contratos e interfaces definidos | 0 | Concluída |
| 2 | Descrição do robô validada | 1 | Concluída |
| 3 | Robô estável e parado no Gazebo | 2 | Concluída |
| 4 | Rodas expostas por `ros2_control` | 3 | Concluída |
| 5 | Movimento Mecanum e odometria validados | 4 | Concluída |
| 6 | Sensores simulados e bridges estáveis | 3 | Concluída |
| 7 | Odometria fundida pelo EKF | 5, 6 | Concluída |
| 8 | Mapeamento 2D reproduzível | 7 | Concluída |
| 9 | Missão simulada A → B → A | 8 | Concluída |
| 10 | Cadeia de comando segura | 5 | Concluída |
| 11 | Bringup explícito para cada perfil | 7, 9, 10 | Concluída |
| 12 | Comunicação industrial somente leitura | 10, 11 | Em andamento |
| 13 | Tração real controlada | 12 | Em andamento |
| 14 | Sensores físicos calibrados | 11 | Planejada |
| 15 | Localização e navegação reais | 13, 14 | Planejada |
| 16 | Cloud e telemetria desacopladas | 11 | Planejada |
| 17 | Comissionamento operacional | 15, 16 | Planejada |

## Sprint 0 — Infraestrutura reproduzível

**Objetivo:** estabelecer a base do repositório e do workspace ROS 2.

**Entregas**

- árvore por domínios `robot`, `system` e `autonomy`;
- README, índice de documentação, convenções e `.gitignore`;
- pacote mínimo `dgbot_description`;
- build isolado do workspace.

**Critério de saída**

- `colcon list` encontra somente os pacotes realmente implementados;
- `colcon build --symlink-install` termina sem falha;
- arquivos gerados não aparecem no Git;
- estrutura e comandos básicos estão documentados.

**Estado:** Concluída.

## Sprint 1 — Contratos e interfaces

**Objetivo:** definir APIs ROS 2 antes de criar dependências entre pacotes.

**Contrato aprovado:** [Contratos de Arquitetura ROS 2](contracts.md).

**Entregas**

- inventário de tópicos, serviços, actions e frames;
- contrato da cadeia de comando, odometria, estado e diagnóstico;
- decisão documentada entre interfaces padrão e customizadas;
- `dgbot_interfaces` somente se houver necessidade comprovada.

**Critério de saída**

- cada interface possui produtor, consumidor, QoS, unidade e frame definidos;
- nenhuma mensagem própria duplica `geometry_msgs`, `nav_msgs`,
  `sensor_msgs`, `std_srvs` ou `diagnostic_msgs`;
- alterações incompatíveis ficam identificadas antes de haver consumidores.

**Estado:** Concluída. O diretório `src/system/interfaces` permanece reservado;
não há necessidade comprovada de criar `dgbot_interfaces` nesta etapa.

## Sprint 2 — Descrição do robô

**Objetivo:** obter um modelo geométrico e dinâmico independente de hardware.

**Entregas**

- revisão do XACRO e remoção da dependência antiga de `dgbot_hardware`;
- uso de URIs `package://` para recursos instalados;
- links, joints, limites, colisões e inércias revisados;
- frames básicos de chassi, rodas e sensores;
- launch de inspeção com `robot_state_publisher` e RViz.

**Critério de saída**

- XACRO expande sem dependência de pacote ainda não implementado;
- `check_urdf` não reporta erro;
- árvore TF é conectada e não possui autoridades duplicadas;
- colisões e inércias passam verificações numéricas e inspeção visual.

**Evidências**

- `dgbot.urdf.xacro` expande e passa no `check_urdf`;
- testes verificam árvore, frames, malhas, colisões, inércias, limites e o
  envelope geométrico do mock derivado do CAD;
- o pacote compila e os testes passam em workspace isolado;
- `view_model.launch.py --show-args` carrega e o bringup headless inicializa
  `robot_state_publisher` e `joint_state_publisher`;
- malhas foram inspecionadas com as transformações do modelo e as rodas estão
  recentralizadas em suas juntas;
- bitola entre centros, raio, contato com o piso e colisão do chassi foram
  alinhados ao envelope aproximado das malhas CAD;
- o damping histórico `10.0` foi retirado da descrição neutra; parâmetros de
  contato serão responsabilidade do perfil Gazebo.

**Estado:** Concluída para o baseline de software. Medições no AMR físico
continuam sendo gate obrigatório antes das Sprints 12 e 13; não são inferidas
a partir do CAD. Em 18 de agosto de 2026, o CAD revisado foi promovido para
`dgbot.urdf.xacro`; o modelo anterior foi removido após a validação integrada.

## Sprint 3 — Simulação mínima

**Objetivo:** fazer o robô permanecer estável e parado no Gazebo Harmonic.

**Entregas**

- mundo mínimo versionado;
- spawn determinístico;
- parâmetros de física documentados;
- bridge apenas para `/clock` quando necessário.

**Critério de saída**

- o robô não cai, salta ou intersecta o solo;
- não há `NaN`, explosão de juntas ou movimento sem comando;
- pose e uso de recursos são medidos durante ensaio com duração definida;
- reiniciar o cenário produz o mesmo estado inicial.

**Tolerâncias do ensaio**

- três execuções headless independentes, cada uma observada por pelo menos
  `30 s` simulados;
- deriva horizontal máxima de `5 mm`;
- valor absoluto de roll, pitch e yaw menor que `0,5 deg`;
- penetração estacionária de contato menor que `1 mm`;
- velocidade angular residual de cada roda menor que `0,01 rad/s`, estimada
  por duas amostras de pose separadas por pelo menos `2 s`.

**Evidências — 5 de agosto de 2026**

- ambiente: ROS 2 Jazzy, Gazebo Sim `8.11.0` / Harmonic, passo de física
  `0,001 s`, fator de tempo real alvo `1,0` e gravidade `-9,80665 m/s²`;
- `simulation.launch.py` iniciou servidor, `robot_state_publisher`, spawn e o
  único bridge permitido, `/clock [rosgraph_msgs/msg/Clock]`;
- o spawn retornou `Entity creation successful` nas três execuções;
- `colcon test` passou com `13` testes, sem falhas ou testes ignorados.

| Execução | Intervalo amostrado | Deriva XY | RPY final | Penetração de contato | Velocidade residual das rodas |
|---:|---:|---:|---:|---:|---:|
| 1 | `169,814–171,984 s` | `3,18e-11 m` | aproximadamente zero | `0,85 µm` | `0 rad/s` |
| 2 | `35,673–37,903 s` | `3,18e-11 m` | aproximadamente zero | `0,85 µm` | `0 rad/s` |
| 3 | `39,895–42,129 s` | `3,18e-11 m` | aproximadamente zero | `0,85 µm` | `0 rad/s` |

Uma amostra headless adicional aos `47 s` registrou `63,9%` de um núcleo e
`231,6 MiB` de RSS combinados para Gazebo, `robot_state_publisher` e bridge de
clock. Esses números são baseline diagnóstico da máquina de desenvolvimento,
não um limite portátil de aceite.

Não foram carregados `ros2_control`, sensores ou bridges de movimento. A
interrupção manual por `Ctrl-C` gera `SIGINT` (`-2`) no processo Gazebo e os nós
ROS 2 encerram de forma limpa; isso não representa falha do ensaio.

**Estado:** Concluída. O mundo mínimo é o baseline estável para os backends e
controladores da Sprint 4.

## Sprint 4 — Controle das rodas

**Objetivo:** expor as quatro rodas pela API de `ros2_control`.

**Entregas**

- perfil `mock` com `mock_components/GenericSystem` para testes sem física;
- perfil `sim` com `gz_ros2_control/GazeboSimSystem` para o Gazebo Harmonic;
- interfaces de comando e estado das juntas;
- `joint_state_broadcaster`;
- `mecanum_drive_controller/MecanumDriveController` e `controllers.yaml`;
- remaps explícitos `cmd_vel/safe -> */reference` e `*/odometry -> odom/raw`;
- limites coerentes com o modelo.

**Critério de saída**

- controladores configuram, ativam e desativam deterministicamente;
- estados das quatro juntas são publicados com nomes e sinais corretos;
- perda ou desativação do controlador envia saída neutra;
- testes verificam ordem e mapeamento das rodas.
- somente um backend e uma autoridade de odometria ficam ativos por perfil.

**Evidências — 10 de agosto de 2026**

- `dgbot_hardware` fornece sobreposições XACRO separadas para
  `mock_components/GenericSystem` e `gz_ros2_control/GazeboSimSystem`;
- os dois XACROs expandem, passam no `check_urdf` e exportam somente
  `position`/`velocity` de estado e `velocity` de comando nas quatro rodas;
- `joint_state_broadcaster` e `mecanum_drive_controller` configuraram e
  ativaram nos dois perfis;
- o workspace completo passou em `28` resultados de teste, sem falha, erro ou
  teste ignorado;
- o mock confirmou os sinais `[+,+,+,+]` no avanço, `[-,+,+,-]` na
  lateralidade à esquerda e `[-,+,-,+]` na rotação anti-horária;
- um comando de avanço fora do limite foi saturado de `20,8333 rad/s` para
  `12,5664 rad/s`, conforme o limite do URDF;
- após o timeout de `0,5 s`, as quatro velocidades retornaram a zero;
- no smoke test do Gazebo, `0,05 m/s` resultou em `1,04167 rad/s` nas quatro
  rodas, odometria `x=0,1225 m` e pose física lida logo depois em
  `x=0,124987 m`; as amostras não foram sincronizadas e não constituem ainda
  uma medição de erro de escala.

Os comandos manuais do ensaio usaram timestamp vazio, e o controlador aplicou
o horário de recepção com aviso. Produtores do DGBOT continuam obrigados pelo
contrato a preencher `header.stamp`; os ensaios automáticos da Sprint 5 devem
usar mensagens corretamente temporizadas.

**Estado:** Concluída. Os backends expõem as mesmas interfaces e somente um
backend e uma autoridade de odometria são carregados por perfil. Métricas de
movimento, contato Mecanum e covariâncias pertencem à Sprint 5. Após a promoção
do CAD, o controlador foi alinhado ao raio `0,0475 m` e a
`lx + ly = 0,500551 m`; ambos os controladores voltaram a ativar no ensaio
integrado.

## Sprint 5 — Movimento básico

**Objetivo:** validar `/cmd_vel` → rodas → `/odom` antes de adicionar autonomia.

**Entregas**

- ensaios separados de frente/trás, lateralidade e rotação;
- ensaio de contrato no perfil `mock` e ensaio de física no perfil `sim`;
- odometria e TF `odom -> base_footprint`;
- validador automático com término pass/fail;
- covariâncias iniciais justificadas.

**Critério de saída**

- sinais e sentidos das quatro rodas passam em todos os movimentos;
- erro de distância, ângulo, acoplamento e repetibilidade é medido contra
  tolerâncias definidas antes do teste;
- existe uma única autoridade para `odom -> base_footprint`;
- comando zero resulta em parada dentro do limite definido.

**Tolerâncias declaradas antes do aceite**

- comando linear de `0,10 m/s` por `1,0 s`, erro máximo de `0,03 m`;
- comando angular de `0,25 rad/s` por `1,0 s`, erro máximo de `0,08 rad`;
- acoplamento máximo de `0,04 m` e `0,08 rad`;
- erro de odometria contra ground truth de `0,04 m` e `0,08 rad`;
- parada em até `0,50 s`;
- duas repetições, dispersão máxima de `0,02 m` e `0,04 rad`.

**Evidências — 19 de agosto de 2026**

- o validador C++ publicou `TwistStamped` temporizado e executou frente, trás,
  esquerda, direita, anti-horário e horário, duas vezes cada;
- o perfil `mock` aprovou os 12 casos com sinais corretos, deslocamentos ideais
  e parada em `0,050 s`;
- o primeiro ensaio Gazebo demonstrou que o antigo cilindro de colisão não
  modelava os roletes; foram implementados 36 roletes passivos somente no
  perfil de simulação, preservando `0,400 kg` por conjunto de roda;
- o ensaio final Gazebo aprovou os 12 casos; piores valores: erro primário
  linear `0,0118 m`, erro primário angular `0,0093 rad`, acoplamento
  translacional `0,0101 m`, acoplamento angular `0,0005 rad`, erro de posição
  da odometria `0,0122 m`, erro de yaw `0,0068 rad` e parada `0,050 s`;
- a dispersão máxima foi `0,0062 m` nas translações e `0,0110 rad` nas
  rotações;
- ground truth foi bridged apenas em `/ground_truth/odom`; seu TF permaneceu
  isolado, deixando o controlador como única autoridade de
  `odom -> base_footprint`;
- covariâncias planares iniciais foram declaradas e justificadas; medições do
  robô físico continuam obrigatórias antes do EKF real.

Relatório reproduzível: [Validação de movimento Mecanum e
odometria](validation/motion.md).

**Estado:** Concluída para `mock` e Gazebo. Não aprova tração real; o backend
físico continua condicionado aos gates das Sprints 12 e 13.

## Sprint 6 — Sensores simulados

**Objetivo:** disponibilizar LiDAR, IMU e câmera simulados com tempo e TF
coerentes.

**Entregas**

- sensores no modelo;
- bridges `ros_gz` mínimos;
- `/scan`, `/imu/data` e streams de câmera;
- QoS, frequências, timestamps e frames documentados.

**Critério de saída**

- tópicos mantêm frequência e latência dentro das tolerâncias definidas;
- mensagens usam frames existentes e tempo simulado;
- o LiDAR produz ranges válidos sem auto-interseção;
- reinício de bridges não duplica publishers ou TF.

**Evidência de saída — 10 de agosto de 2026**

- `dgbot_sensors` compõe o XACRO neutro, o único backend
  `gz_ros2_control` e três sensores Gazebo sem reintroduzir o plugin nativo de
  movimento;
- seis bridges `GZ_TO_ROS` usam QoS `SENSOR_DATA`; `/clock`, rodas, odometria
  e TF continuam com seus donos existentes;
- em Gazebo Harmonic 8.11.0 headless: LiDAR `15,0 Hz`, IMU `49,9 Hz`, cor e
  `camera_info` `30,2 Hz`, depth/points entre `25,9` e `28,5 Hz` no NUC;
- todos os headers usaram tempo simulado e frames existentes; cada stream teve
  um publisher após reinício;
- a latência P95 medida contra `/clock` ficou entre `1 ms` e `34 ms`, abaixo do
  teto de `50 ms` adotado para este perfil headless;
- o scan teve 819 amostras, 123 retornos finitos e alvo central a `1,60 m`,
  acima do mínimo de `0,05 m`, sem auto-interseção;
- RGB `640×480 rgb8`, depth `640×480 32FC1` e nuvem organizada `640×480`
  com campos `x/y/z/rgb` foram recebidos;
- XACRO, URDF e SDF foram aceitos, as cinco malhas foram resolvidas e a suíte
  terminou com 44 testes sem erro, falha ou skip.

As bandas de aceite do perfil atual são ±10% da taxa configurada para LiDAR,
IMU, RGB e `camera_info`, e `25–33 Hz` para depth/points renderizados no NUC.
Para o ensaio headless local, a latência P95 em tempo simulado deve permanecer
abaixo de `50 ms`. Extrínsecas e desempenho dos sensores físicos continuam
pertencendo à Sprint 14.

**Estado:** Concluída para simulação. Hardware físico pendente da Sprint 14.
O modelo promovido foi revalidado em 18 de agosto de 2026 com os seis streams
ROS presentes e frames coerentes; as taxas de referência continuam sendo as
medidas no ensaio formal de 10 de agosto.

## Sprint 7 — Localização e EKF

**Objetivo:** fundir odometria e IMU sem superestimar o yaw Mecanum.

**Entregas**

- configuração do `robot_localization`;
- contrato para `/odom/raw`, `/odometry/filtered` e TF;
- covariâncias e variáveis fundidas documentadas;
- testes de sensor ausente, atraso e reinício.

**Critério de saída**

- apenas uma fonte publica `odom -> base_footprint`;
- não existem loops ou saltos de TF;
- yaw, velocidade lateral e covariância são avaliados em trajetórias conhecidas;
- perda de IMU ou odometria tem comportamento observável e seguro.

**Estado:** Concluída somente em simulação em 17 de setembro de 2026.
O contato foi corrigido para o modelo reduzido de atrito direcional do
exemplo oficial Gazebo Sim 8, preservando visual, raio e massa. A predição
do EKF recebe comandos `TwistStamped` em `base_footprint`, com timeout
`0,5 s` igual ao controlador. Nenhuma tolerância de aceite foi relaxada.
Build aprovado; suíte estrutural: 90 verificações reportadas pelo colcon,
sem erros/falhas. Dois gates completos aprovados, com `0 kg` e `20 kg` de
carga simulada: 32 movimentos, perdas/atrasos/entradas inválidas, TF único
e reinício com origem restaurada. Saúde inválida é observável; a parada
testada depende de cessar comandos e do watchdog independente, não do EKF.
Safety continua na Sprint 10, sem autorização de hardware ou capacidade
nominal de carga. Relatório e evidências históricas em
`docs/validation/sprint7-report.md`; comandos em
`docs/validation/localization.md`.

## Sprint 8 — SLAM 2D

**Objetivo:** criar e salvar mapas 2D reproduzíveis.

**Entregas**

- perfil de mapeamento do SLAM Toolbox;
- contrato `map -> odom`;
- procedimento de exploração e salvamento;
- diretório de artefatos separado dos mapas aprovados.

**Critério de saída**

- `/scan`, `/map` e `/tf` permanecem consistentes;
- fechamento de loop é avaliado com métricas definidas;
- mapa salvo pode ser carregado em uma execução limpa;
- origem, resolução, versão e ambiente do mapa ficam registrados.

**Implementação — 17 de setembro de 2026**

- `mapping_sim.launch.py` reutiliza o EKF/fábrica/sensores da Sprint 7 e
  compõe o SLAM Toolbox oficial em modo assíncrono com lifecycle/autostart;
- `slam_mapping.yaml` declara frames, relógio simulado, resolução de `0,05 m`,
  limites do scan e loop closing; não cria segunda autoridade de odometria;
- RViz de mapeamento em `map`, exportação PGM/YAML + posegraph/data e
  manifesto versionado/hashes, sem aprovação nem sobrescrita automática;
- `saved_map.launch.py` recarrega somente o raster por map server;
- testes estruturais/offline e gate headless opt-in com dois circuitos em
  duas execuções, retorno SLAM/ground truth e recarregamento de todas as células.

**Estado:** Concluída para simulação. Duas execuções, cada uma com dois
circuitos, exportação e reload integral aprovados; autoridade TF única e
teste negativo de duplicação aprovados. A máscara oficial do chassi corrigiu
a divergência sem mudar geometria/física ou ampliar tolerâncias.
Maior erro relativo XY no retorno: `0,0542 m`; erro P95 de superfície até
`0,0820 m`. Relatórios Ceres registraram otimização automática de loop.
Mapa parcial `maps/factory_floor/sim-v001`, exclusivo da simulação; não
certifica cobertura total, calibração ou operação física. Restauração do grafo
fica para incremento posterior; a navegação prossegue na Sprint 9 abaixo.
[Relatório e evidências](validation/sprint8-report.md). Procedimento e tolerâncias:
[validação do mapeamento](validation/mapping.md).

## Sprint 9 — Navegação simulada

**Objetivo:** executar missão repetível A → B → A em simulação.

**Entregas**

- Nav2, costmaps, footprint, planner e controller;
- behavior tree e recovery behaviors;
- waypoints versionados;
- cenário automático de missão.

**Critério de saída**

- lifecycle sobe sem intervenção manual;
- metas A → B → A terminam dentro das tolerâncias definidas;
- cancelamento, obstáculo, perda de scan e timeout levam a comportamento seguro;
- costmaps são inspecionados contra obstáculos fantasmas e footprint incorreto.

**Estado:** Concluída para simulação. Pacote `dgbot_navigation` implementado em
18/09/2026, com AMCL Omni, NavFn, DWB holonômico, costmaps, BT/recoveries,
missão A -> B -> A e barreira temporária exclusiva da simulação. O gate
dinâmico aprovou A -> B -> A com 0/20 kg, autoridade TF única, cancelamento,
perda de scan, obstáculo frontal marcado no costmap, timeout e watchdog.
Maior erro XY em world: `0,0951 m`; parada após perda de scan: `0,316 s`.
Build limpa dos cinco pacotes e 144 resultados colcon aprovados.
Mapa parcial da Sprint 8;
hardware físico e safety completo não estão autorizados.
[Relatório](validation/sprint9-report.md) e [procedimento](validation/navigation.md).

## Sprint 10 — Segurança e autoridade de comando

**Objetivo:** garantir que somente comandos autorizados cheguem ao backend.

**Entregas**

- entradas distintas para Nav2, teleop e testes;
- arbitragem com prioridade, validade e timeout;
- saída exclusiva aprovada pelo safety;
- E-stop lógico latched com reset explícito;
- modelo para integração futura com relé e CLP conforme NR-12.

**Critério de saída**

- nenhum produtor publica diretamente no backend;
- watchdog nunca assina e publica no mesmo tópico;
- comando ausente, inválido ou vencido resulta deterministicamente em zero;
- reinício de nó, perda de rede e E-stop são cobertos por testes.

**Evidências — 25 de setembro de 2026**

- `dgbot_safety` implementado em C++ como único publisher autorizado de
  `/cmd_vel/safe`;
- fontes Nav2, teleop e teste separadas, com prioridade, validação temporal,
  frame, faixa e watchdog monotônico;
- E-stop lógico latched, reset explícito, habilitação operacional, heartbeat
  físico configurável e diagnóstico;
- falha latched quando surge publisher concorrente, incluindo processo com o
  mesmo nome ROS;
- cadeia Nav2 migrada para `cmd_vel/nav_candidate -> sim_command_gate ->
  cmd_vel/nav -> command_safety`;
- build limpo dos 6 pacotes e 150 testes padrão sem falha/erro/skip;
- gates dinâmicos: 4/4 DDS, 1/1 drivetrain mock, 1/1 integração sintética de
  navegação e 12/12 movimentos nos backends mock e Gazebo;
- no mock, parada em `0,0179 s` após E-stop, `0,2583 s` após perda de fonte e
  `0,4979 s` após morte do processo safety.
- regressão integral do Nav2 repetida em 21/10/2026: 4/4 casos, incluindo
  A -> B -> A com 0 kg e 20 kg, falhas e obstáculo físico no Gazebo.

Relatório e reprodução: [aceite da Sprint 10](validation/sprint10-report.md) e
[validação da segurança lógica](validation/safety.md).

**Estado:** Concluída para software, mock e simulação. Esta aprovação não
autoriza escrita em hardware industrial: E-stop físico, relé/CLP, STO e gates
NR-12 continuam obrigatórios nas Sprints 12/13.
Testes integrados com a Sprint 9 concluídos em 21/10/2026.

## Sprint 11 — Bringup e perfis

**Objetivo:** oferecer entradas de execução reproduzíveis e sem configuração
implícita.

**Entregas**

- launches pequenos para `description`, `base`, `sim`, `slam`,
  `localization` e `navigation`;
- perfis explícitos `sim`, `real` e `hybrid` quando existirem;
- parâmetros separados por backend;
- diagnóstico inicial dos componentes.

**Critério de saída**

- cada launch declara entradas e dependências;
- perfil real não carrega configuração simulada implicitamente;
- trocar backend preserva as APIs ROS aprovadas;
- desligamento encerra controladores e processos em ordem segura.

**Estado:** Concluída para software, mock e simulação em 21 de outubro de 2026.
Seis launches, sete pares modo/backend, supervisor C++ e encerramento
coordenado implementados. Aceite: 178 testes padrão, 10 cenários de bringup e
4 de regressão Nav2 aprovados. Perfis `real`/`hybrid` seguem recusados até
implementação e validação física. A dependência de aceleração no WSL e o
término forçado do renderizador após parada segura estão registrados no
[relatório da Sprint 11](validation/sprint11-report.md).

## Sprint 12 — Comunicação industrial

**Objetivo:** integrar NUC e CLP inicialmente sem autoridade de movimento.

O inventário, as evidências históricas e as decisões que limitam esta sprint
estão em [Hardware físico do AMR](hardware.md).

**Entregas**

- mapa oficial e versionado de registradores;
- unidades, escalas, endianness, permissões e timeouts;
- cliente somente leitura;
- diagnóstico de CLP, rede e quatro drives;
- simulador ou mock para testes de falha.

**Critério de saída**

- leitura é repetível e não habilita torque;
- desconexão, valor fora de faixa e reconexão são testados;
- nenhum endereço ou objeto CANopen é usado com base apenas em hipótese;
- revisão conjunta de software, elétrica, CLP e safety libera a escrita.

**Estado:** Em andamento em 23 de outubro de 2026: software e aceite offline
concluídos, com 218 testes padrão, 16 cenários industriais e 5 regressões mock
aprovados. Mapa oficial, programa/versão do CLP, identificação dos drives e
ensaio físico sem torque permanecem pendentes. Não há autorização de escrita
nem liberação automática para a Sprint 13. Evidências e limites no
[relatório da Sprint 12](validation/sprint12-report.md).

## Sprint 13 — Tração real controlada

**Objetivo:** validar a tração física dos quatro eixos, com feedback medido,
autoridade de comando única e progressão de bancada até movimento em área
isolada. Não inclui navegação autônoma, sensores físicos ou produção.

**Estado:** Em andamento em **26/10/2026**. Contrato de software e protótipo
C++ `DgbotSystem` implementados para ensaio sintético loopback, sem mapa ou
destino físico. 13A tem revisão física pendente; 13B tem aceite offline próprio,
sem substituir a integração operacional do supervisor real. Os gates 13C–13E
continuam fechados pelas pendências físicas de G0/Sprint 12. Não houve escrita
no AMR ou habilitação de torque físico. Reprodução e resultados em
[validação industrial](validation/industrial.md#tração-offline--sprint-13).

### Base da decisão

O [estudo complementar das referências](references.md#estudo-direcionado-à-sprint-13)
favorece separar controle, transporte, feedback e proteção local. Linorobot
contribui com watchdog no dispositivo e odometria medida; Zero to Robot, com
comissionamento incremental; Yahboom, com calibração por medição externa.
Nenhum desses exemplos aprova o protocolo ou os limites do nosso CLP.

**Proposta a aprovar com a automação, não decisão já encerrada:** manter a
cinemática no `mecanum_drive_controller`, conforme os
[contratos](contracts.md) e o [backend previsto](architecture/backends.md).

```text
intenções → dgbot_safety → /cmd_vel/safe (TwistStamped)
  → mecanum_drive_controller → quatro comandos de junta (rad/s)
  → dgbot_hardware/DgbotSystem → Modbus TCP → Delta AS228T
  → CANopen/CiA 402 → quatro drives → motores/encoders
```

O CLP executaria permissivos operacionais, sequenciamento dos drives,
watchdogs e aplicação coordenada das referências; o drive fecharia sua malha
de velocidade. A cadeia de proteção física deve funcionar independentemente
do ROS e não é certificada pela presença de CLP, CANopen ou watchdog.
Se o programa real do CLP já calcular a cinemática ou aceitar somente comando
de corpo, revisar essa divisão antes de implementar: não duplicar cinemática
ou converter rodas → corpo → rodas para acomodar um contrato incompatível.

### Gate de entrada físico — G0

Pode-se desenvolver lógica e testes offline antes deste gate; **não se pode
conectar um cliente de escrita ao AMR ou energizar tração** sem sua aprovação.
São exigidos:

- encerramento das pendências físicas da Sprint 12, incluindo leitura
  repetível sem torque e revisão conjunta de software, elétrica, CLP e safety;
- inventário dos quatro drives/motores/encoders, modelos, firmware, manuais
  e EDS; confirmar variante do AS228T, projeto/versão do CLP, rede CAN e IDs;
- backup e identificação verificável do programa do CLP e mapa oficial R/W,
  com responsáveis pela alteração, revisão e autorização;
- diagrama elétrico e procedimento de parada independente aprovados,
  incluindo comportamento de potência, freios e STO **quando existentes**;
- massa, montagem das rodas, raio efetivo, entre-eixos, bitola, redução,
  resolução do encoder e limites físicos medidos/aprovados;
- responsáveis pelo ensaio, suporte mecânico, isolamento, observação, critérios
  de aborto e retorno ao estado sem torque definidos.

Os valores históricos de motor, redução e geometria em [hardware](hardware.md)
não são limites de operação. Não assumir modo de velocidade, PDO ou sequência
CiA 402 apenas pelo nome do perfil; selecionar pelos manuais dos drives.

### Pacotes de trabalho e gates

| Etapa | Entrega | Gate para avançar | Situação em 26/10/2026 |
|---|---|---|---|
| **13A — Contratos de acionamento** | Decisão ROS/CLP, protocolo de comando/feedback, estados, temporização, permissivos, limites e matriz de parada | Revisão conjunta; nenhum endereço, modo ou valor físico presumido | Contrato de ensaio documentado na v0.7; aprovação física pendente |
| **13B — Backend e aceite offline** | Plugin C++, transporte de escrita separado, fixture de CLP, testes de falha e integração com safety/supervisor | CI sem hardware e regressões mock/sim aprovadas; não libera movimento | Protótipo e cadeia safety/Mecanum validados offline; adaptação e supervisor real pendentes |
| **13C — Integração sem torque** | Comunicação com CLP real, sessão/ACK, estados dos quatro drives e bloqueios | G0 aprovado; torque fisicamente impedido por procedimento independente; nenhum enable inesperado | Não executada; G0 não liberado |
| **13D — Rodas suspensas** | Identificação, escalas, sentidos, limites, resposta de parada e falhas | Suporte e procedimento aprovados; todos os eixos e falhas passam antes de contato com o chão | Não executada |
| **13E — Piso isolado** | Movimento básico, medição externa, parada e repetibilidade | Liberação formal de 13D; resultados dentro das tolerâncias previamente aprovadas | Não executada |

Aceite local do protótipo: **55 casos novos** (26 unitários, 18 TCP, 8 de
plugin e 3 de cadeia integrada). Regressões: 234 estáticos/unitários, 53
runtimes, 5 de bringup sem Gazebo e 22 medições de movimento no Gazebo
aprovados. Os novos testes já estão incluídos nos totais de seus respectivos
gates; não somar 55 novamente. Evidências, versões e limites em
[validação industrial](validation/industrial.md#execução-local--26102026).

Cada etapa termina com revisão de evidências. Falha de um gate interrompe a
progressão; reconectar, reiniciar ou repetir até passar não substitui análise
da causa. Não há liberação automática por término de testes de software.

### 13A — Contratos que precisam ser fechados antes do driver

1. **Comando coerente dos quatro eixos.** Definir ordem por nomes de juntas,
   unidades, sinais, escalas, endianness, endereços PDU e allowlist de escrita.
   Prever versão do protocolo/programa, identificação de sessão/boot,
   sequência de comando e confirmação de aplicação pelo CLP. Escrita FC16
   bem-sucedida não comprova consumo pelo programa nem aplicação pelos drives.
   Definir staging/commit ou mecanismo equivalente se o CLP não garantir
   aplicação conjunta; leituras em múltiplos blocos também precisam de
   contador/snapshot para não misturar ciclos.
2. **Validade de comando e estado.** Distinguir recebimento TCP, ACK do CLP,
   referência aceita pelo drive e velocidade medida. Renovar a autorização
   temporária de movimento somente com nova geração válida de comando;
   retransmissão de valor em cache, tráfego de diagnóstico e heartbeat de
   rede não podem manter movimento após travamento do controller manager.
   Prever contador/idade de aquisição dos encoders: posição constante pode
   significar robô parado, não necessariamente amostra congelada.
3. **Estados e habilitação.** Definir desarmado → pronto → habilitado → falha,
   condições físicas de cada transição e a interface interna com supervisor.
   `auto_arm=false` no perfil real; lifecycle ativo não significa torque
   autorizado. `/system/arm` deve depender de permissivos atuais, feedback
   válido dos quatro eixos e comando zero. Reset lógico não envia fault reset
   CiA 402 automaticamente. Reinício, reconexão ou ACK perdido invalidam a
   sessão e exigem reconciliação e rearme explícito, sem replay de não zero.
4. **Limites coordenados.** Aprovar velocidades, aceleração/desaceleração,
   corrente/torque e tratamento de inversão. A validação simulada já mostrou
   que limitar cada roda separadamente pode alterar o movimento do corpo
   ([evidência](validation/motion.md)). Proposta conservadora para comissionar:
   rejeitar o vetor completo fora do envelope e inibir movimento. Se for
   escolhida redução uniforme das quatro referências, documentar e testar
   essa política; não introduzir clipping individual silencioso. Rampas e
   paradas precisam de limites coerentes também no CLP/drives.
5. **Tempos e reação a falhas.** Fixar período de controle/I/O, idade máxima
   de comando, ACK e feedback, watchdog do CLP e heartbeat CAN, além do tempo
   e distância admissíveis de parada. Medir latência e pior caso relevante;
   não herdar os 100 Hz ou timeouts de mock/sim como aprovação física. Definir
   a reação quando não houver comunicação ou feedback suficiente para
   confirmar parada; envio de zero não é prova de imobilidade.

Os valores numéricos e tolerâncias ficam pendentes até revisão dos manuais,
medições e análise de riscos pelos responsáveis. Registrar quem aprovou cada
limite e sua evidência antes do ensaio correspondente.

### 13B — Implementação de software e pendências

- **`dgbot_hardware`:** um `SystemInterface` C++ para as quatro rodas, exportado
  por pluginlib como `dgbot_hardware/DgbotSystem`. Interfaces de comando
  `velocity` e estado `position`/`velocity`, em rad e rad/s. Usar a API dos
  headers instalados do Jazzy; não copiar assinaturas antigas ou de Rolling.
- **I/O separado do controle:** `read()`/`write()` trocam snapshots/buffers
  limitados; operações Modbus e reconexão têm prazos finitos fora do loop
  crítico. O protótipo usa um worker proprietário do transporte; não habilita
  uma segunda rotina async do framework disputando o mesmo socket. A medição
  dos prazos físicos ainda é necessária; não prometer tempo real rígido sobre TCP.
- **Feedback real:** resolver juntas por nome, converter contagens, redução,
  sinal e rollover exatamente uma vez. Não espelhar comando como encoder,
  integrar referência para fingir medição ou substituir feedback perdido por
  zero. Reboot/descontinuidade do contador invalida estado até recuperação
  explícita. Falha de um eixo inibe a base inteira; sem modo de três rodas.
- **Preservar a Sprint 12:** não adicionar escrita a `ReadOnlyTcp`, relaxar
  seu schema ou reutilizar mapa sintético como mapa físico. Criar transporte,
  validação de mapa e fixture de acionamento separados, com allowlist,
  destino explícito e testes somente loopback/transporte injetado na CI.
- **Um proprietário do I/O industrial em operação:** evitar monitor e backend
  comandando/consultando independentemente o CLP. O modo de comissionamento
  somente leitura é exclusivo do modo de tração. Publicar observabilidade
  pelo backend em `/drive/status` (`DiagnosticArray`), sem segundo socket
  diagnóstico por padrão.
- **Pendente no físico — `dgbot_bringup` + `dgbot_safety`:** perfil real básico inicialmente
  desarmado, `use_sim_time=false`, permissivos físicos frescos e falhas
  latched. Integrar saúde industrial e confirmação de habilitação ao
  supervisor, não apenas presença de tópicos. Manter fonte de teste bloqueada
  por padrão e a autoridade exclusiva de `/cmd_vel/safe`. Definir no contrato
  a interface de enable/ACK antes de codificar, preferindo tipos ROS padrão.
- **Descrição e controladores:** preservar nomes de juntas e reutilizar
  configuração do controlador com geometria/limites reais aprovados. O plugin
  não assina `cmd_vel` e não publica odometria ou `/joint_states` em paralelo:
  isso cabe ao controlador e ao `joint_state_broadcaster`. No perfil básico,
  uma única autoridade de TF local; EKF físico fica para a Sprint 15.

Artefatos previstos ficam em `include/`, `src/`, `test/`, configuração e
registro de plugin dos pacotes existentes. Launches permanecem em Python.
Não criar novo pacote de bridge, firmware STM32 ou interfaces customizadas
apenas para reproduzir exemplos externos. Templates físicos não terão
endereços/limites executáveis por padrão. Perfis `real`/`hybrid` continuam
recusados enquanto as respectivas condições de liberação não forem atendidas;
não habilitar `hybrid` como consequência desta sprint.

### Matriz mínima de falhas

Executar primeiro com fixture offline e depois no gate físico apropriado,
com procedimento e energia limitados. Registrar detecção, reação, tempo de
parada quando mensurável e condições de recuperação de cada cenário.

| Falha injetada | Comportamento a demonstrar |
|---|---|
| Fonte de comando, safety, controller manager ou NUC para/trava | Nenhum comando antigo mantém movimento; watchdog local independente atua |
| Ethernet cai/atrasa; resposta de escrita/ACK se perde | Estado de execução desconhecido inibe e é diagnosticado; sem retry cego ou rearme automático |
| Sessão antiga, sequência repetida ou comando parcial | CLP não aplica referência vencida ou combinação de eixos de ciclos diferentes |
| CLP reinicia/trava ou programa/versão diverge | Sessão é invalidada; operação não retorna por simples reconexão |
| CAN perde nó/heartbeat, entra em bus-off ou um drive falha | Os quatro eixos são tratados como uma base acoplada e seguem a parada aprovada |
| Encoder congela, fica inválido ou muda escala/origem | Feedback é invalidado sem fabricar movimento/parada; recuperação explícita |
| Limite, inversão ou comando inválido é solicitado | Envelope e rampas aprovados são respeitados; sem saturação individual oculta |
| E-stop atua ou permissivo físico deixa de estar atual | Proteção física atua sem depender do ROS; reset não provoca retomada |
| Shutdown/deactivate/on_error ocorre com comunicação perdida | Processo não declara parada física apenas porque tentou escrever zero |

O tratamento de erro do ros2_control deve ser testado por lifecycle, mas não
substitui a reação do CLP/drives quando o NUC perde a capacidade de atuar.

### 13C–13E — Sequência de comissionamento e medição

1. **Sem torque:** confirmar identidade do programa, mapa e drives, coerência
   de snapshots, ACK, invalidade de sessão antiga e ausência de habilitação
   espontânea em boot, falha e reconexão. Escritas de teste só com G0 aprovado
   e torque impedido independentemente do software em teste.
2. **Suspenso:** identificar roda/drive/encoder individualmente com baixa
   energia e procedimento aprovado; confirmar sentido, contagens por volta e
   conversão para rad/s por referência física conhecida. Usar depois os quatro
   eixos. Modo de engenharia individual, se necessário, exige transferência
   explícita de autoridade e exclusão do controlador da base; não é um bridge
   paralelo que contorna safety. Não usar rotinas externas de PWM/RPM máximo.
3. **Piso isolado, sem Nav2:** frente/trás → lateral → rotação → diagonais →
   movimentos combinados e inversões com rampas. Aumentar gradualmente apenas
   dentro do envelope liberado. Medir distância, ângulo, velocidade e parada
   com referência independente; a própria `/odom/raw` não valida sua escala.
4. **Repetição:** definir quantidade de repetições, tolerâncias e condições de
   piso/carga antes do teste. Não assumir carga de 20 kg ou números de torque
   da simulação como ponto inicial. Conservar resultados reprovados e avaliar
   escorregamento Mecanum, especialmente lateral e em movimento combinado.

### Critério de saída e evidências

A sprint só termina com 13E aprovado, não com o build do plugin. O relatório
de aceite deve identificar revisão Git, inventário e firmware, programa do
CLP, revisão dos mapas e parâmetros, responsáveis e liberação de cada gate.
Guardar logs/bags com comando, sequência/ACK, feedback, estados e diagnóstico,
mais medições externas, latências e matriz de falhas preenchida. Comprovar
parada e recuperação sem retomada automática; quando faltar feedback, não
declarar imobilidade apenas a partir do diagnóstico lógico.

Aceite offline exige carga/lifecycle do plugin, codec, escalas, sessão,
timeouts, coerência dos quatro eixos e falhas testados, além de regressões
mock e Gazebo sem perda de movimento lateral/combinado. CI não acessa CLP
físico, não contém destinos industriais e não substitui 13C–13E.

**Primeiro passo de execução:** 13A e coleta dos itens pendentes do G0,
principalmente projeto do CLP, mapa R/W e manuais/EDS dos drives. Sensores
físicos, fusão EKF, SLAM/Nav2 reais, cloud e operação produtiva continuam nas
Sprints 14–17; não simular sensores para satisfazer prontidão do perfil real.

## Sprint 14 — Sensores físicos

**Objetivo:** integrar e calibrar a percepção usada no robô real.

O histórico documenta uma bancada com OLEI LR-1BS5H e D455, mas a seleção do
LiDAR a integrar precisa ser confirmada no AMR antes de escolher o driver.

**Entregas**

- seleção confirmada do LiDAR e driver compatível;
- `sick_scan_xd` quando o modelo físico for suportado;
- `realsense2_camera`;
- fonte de IMU real;
- TF extrínseca, rede, USB e sincronização temporal caracterizadas.

**Critério de saída**

- frequências, latências, perdas e largura de banda são medidas em mais de um
  ensaio;
- frames refletem a montagem mecânica final;
- bags permitem desenvolvimento offline;
- falha ou degradação de cada sensor é diagnosticada.

**Estado:** Planejada.

## Sprint 15 — Localização e navegação reais

**Objetivo:** mapear, localizar e navegar no ambiente físico com segurança.

**Entregas**

- EKF e parâmetros reais;
- mapa aprovado e perfil de localização;
- footprint e costmaps medidos;
- AMCL ou solução de localização escolhida;
- missão A → B → A e procedimentos de recuperação.

**Critério de saída**

- repetibilidade de pose e metas atende tolerâncias definidas;
- obstáculo, perda de localização e perda de sensor levam à parada ou
  recuperação aprovada;
- não existe bypass da cadeia de safety;
- ensaio é repetido em condições operacionais representativas.

**Estado:** Planejada.

## Sprint 16 — Cloud e telemetria

**Objetivo:** disponibilizar observabilidade remota sem controlar diretamente
o movimento.

**Entregas**

- diagnósticos e estado do sistema;
- logs estruturados e política de retenção;
- transporte autenticado e configuração por ambiente;
- operação offline e reconexão.

**Critério de saída**

- perda da cloud não afeta controle ou safety;
- segredos não são versionados;
- largura de banda, persistência e reconexão são testadas;
- comandos remotos, se futuramente necessários, exigem contrato e análise de
  risco próprios.

**Estado:** Planejada.

## Sprint 17 — Comissionamento

**Objetivo:** liberar o DGBOT como plataforma operacional reproduzível.

**Entregas**

- checklists de energização, operação e desligamento;
- versões e parâmetros aprovados;
- backup, restauração e instalação limpa;
- manutenção, rollback e coleta de evidências;
- treinamento e demonstração da missão.

**Critério de saída**

- missão é repetível em operação prolongada;
- falhas previstas possuem resposta e recuperação aprovadas;
- safety físico e lógico é validado pelos responsáveis;
- instalação limpa reproduz software, configuração e mapa liberados.

**Estado:** Planejada.

## Lições recuperadas da implementação anterior

Estas observações orientam novos testes, mas não comprovam o estado atual:

- o LiDAR simulado exigiu atenção a auto-interseção, pose e renderização OGRE2;
- Nav2 Jazzy apresentou conflito ao registrar plugins BT internos novamente;
- `docking_server` exigiu configuração explícita compatível com a versão usada;
- costmaps chegaram a apresentar obstáculos aparentemente invisíveis;
- um validador Mecanum manual ajudou a detectar sinal, escala e acoplamento,
  mas precisa virar teste automático;
- o watchdog antigo assinava e publicava no mesmo `/cmd_vel`, arquitetura que
  não será repetida;
- LiDAR e RealSense funcionaram em bancada, porém a calibração final dependia
  da montagem mecânica;
- endereços Modbus, objetos CANopen, escalas e word order antigos eram
  hipóteses, não contratos aprovados.

## Decisões abertas

| Decisão | Deve estar resolvida até |
|---|---:|
| Licença do workspace | Sprint 1 |
| Interfaces customizadas realmente necessárias | Sprint 1 |
| Massa, geometria e limites físicos aprovados | Antes da Sprint 13; baseline de software concluído na Sprint 2 |
| Autoridade de odometria e TF | Sprint 5 |
| Nomes da cadeia de comando e prioridades | Sprint 10 |
| Modelo exato do LiDAR físico | Sprint 14 |
| Mapa oficial do CLP e backend industrial | Sprint 12 |
| Divisão da cinemática ROS/CLP e protocolo coerente dos quatro eixos | Sprint 13A, antes do backend de escrita |
| Modo/PDO dos drives, permissivos, limites e orçamento de parada | Sprint 13A; antes de qualquer ensaio físico correspondente |
| Tolerâncias quantitativas de cada ensaio | Antes do aceite da sprint correspondente |
