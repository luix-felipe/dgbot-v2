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
| 14 | Sensores físicos calibrados | 11 | Em andamento (offline parcial) |
| 15 | Localização e navegação reais | 13, 14 | Em andamento (offline parcial) |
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

Complemento de infraestrutura em 10/11/2026: instalador explícito para
Ubuntu 24.04 nativo/WSL2, com check, plano e preparação apt/rosdep. Fluxos
validados por fixtures e check no ambiente existente, não por instalação
real em uma máquina nova. [Procedimento e limites](development/installation.md).
Não altera o aceite simulado ou os gates físicos das demais sprints.
Na revisão de propósito geral, o arquivo passou a ser autônomo, incluindo
stacks usuais de desenvolvimento/controle/autonomia sem manifestos do DGBOT.
A leitura de dependências de qualquer projeto é opt-in por `--workspace`;
os alvos Make continuam selecionando explicitamente este workspace.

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
  → dgbot_hardware/DgbotSystem → Modbus TCP → Delta AS228P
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
  e EDS; confirmar código completo do AS228P identificado no frontal,
  projeto/versão do CLP, rede CAN e IDs;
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
Essas contagens pertencem ao ensaio de 26/10/2026. Na revisão de 28/10, os
logs temporários originais estavam indisponíveis; o
[registro de rastreabilidade](validation/industrial.md#rastreabilidade--revisão-de-28102026)
documenta a limitação, sem representar reexecução ou novo aceite.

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

**Objetivo:** disponibilizar percepção física rastreável — LiDAR, RGB-D e
IMU — com TF, unidades, tempo, qualidade e recuperação caracterizados antes
da localização/navegação real.

**Estado:** Em execução parcial em **28/10/2026**. OLEI LR-1BS5H e RealSense
D455 informados pelo responsável; detalhes físicos de 14A ainda pendentes.
Parte de 14B implementada: monitor C++, preflight, fixtures e replay sintético.
Nenhum driver instalado/iniciado ou sensor físico configurado; 14C–14F não
executados. [Inventário](validation/sensors-inventory.yaml) e
[procedimento/evidências](validation/sensors.md). A Sprint 13 permanece parcial.

O planejamento original desta data estudou o histórico `faa4ae8`, os contratos
e as [fontes técnicas](references.md#estudo-direcionado-à-sprint-14). A execução
offline não fecha as decisões de hardware nem modifica a árvore TF física.

Aceite local do subescopo offline: 26 casos C++, 48 de política e oito runtimes
de sensores aprovados; regressão estática dos sete pacotes e 45 testes dos
atalhos também aprovados. Casos novos já estão nos seus respectivos totais;
ver [relatório e limitações](validation/sensors.md#execução-local--28102026).
Isso não conclui 14B físico nem autoriza 14C.

Em 01/12/2026, a preparação de 14B ganhou um parser C++ em memória para o
formato de referência OLEI LR-1F/LR-1BS v2.0. Os testes usam datagramas
sintéticos. O driver, a montagem de scans e a confirmação de compatibilidade
com a unidade instalada ainda estão pendentes.
[Escopo e validação do parser](validation/sensors.md#parser-offline-do-lidar-olei).

### Escopo e dependências

O perfil `real_sensors` será uma **bancada sem autoridade de movimento**:
drivers físicos, descrição/TF, diagnóstico, RViz opcional e captura de dados.
Não carrega Gazebo, `ros_gz_bridge`, controller manager, mock de rodas, cliente
industrial, EKF, SLAM ou Nav2; não publica intenção de velocidade nem chama
armamento. Não cria `/system/ready=true` a partir de sensores saudáveis.

É possível prepará-lo em paralelo à Sprint 13. Para operar sensores montados
no AMR, porém, exigir procedimento independente de bloqueio de tração,
alimentação/montagem verificadas e responsável pela bancada. Ensaios que
movam a base dependem dos gates físicos da Sprint 13; não fazem parte do
aceite estacionário de sensores. A Sprint 15 depende de ambas as entregas
físicas, não apenas de seus testes offline.

### Estratégia recomendada e decisões de 14A

| Item | Recomendação | Confirmação necessária |
|---|---|---|
| LiDAR | OLEI LR-1BS5H identificado pela etiqueta fotografada | Firmware, manual de protocolo aplicável, interface configurada e montagem/calibração |
| Driver LiDAR | Preferir driver mantido e compatível; `sick_scan_xd` somente para modelo SICK suportado | Build Jazzy e teste do modelo/release escolhido; um driver OLEI de outro modelo não comprova compatibilidade |
| OLEI, se confirmado | Parser/reassembler C++ testável fora do ROS, caso não haja driver adequado | Manual e capturas autorizadas para validar o protocolo legado; licença antes de reutilizar código externo |
| RGB-D | `realsense2_camera`, selecionando unidade explícita, sem escolher a primeira câmera disponível | D455/variante, serial, firmware, USB 3, perfis anunciados e combinação wrapper/SDK |
| IMU | Avaliar primeiro a IMU integrada da D455; sensor separado apenas se os requisitos não forem atendidos | Streams da unidade, ruído/bias, montagem, vibração, tempo e disponibilidade requeridos |
| TF interno RealSense | Preferir o driver como autoridade das extrínsecas calibradas; URDF apenas para a montagem no chassi | Revisão explícita dos contratos antes de implementar a exceção física |

A D455 possui acelerômetro/giroscópio, mas isso não confirma a disponibilidade
ou suficiência da unidade instalada. Seu uso também cria uma dependência comum
USB/alimentação com a câmera, que deve entrar na análise de falhas. A
unificação de accel/gyro não produz orientação absoluta: sem orientação
estimada, usar a semântica de indisponibilidade de `sensor_msgs/Imu`, não um
quaternion de yaw fictício. A seleção de variáveis e ajuste do EKF ficam na
Sprint 15; o baseline atual usa somente velocidade angular z da IMU.

### Etapas e gates de execução

| Etapa | Entrega | Gate de saída |
|---|---|---|
| **14A — Inventário e contratos** | Modelos, documentação, versões, perfis, tópicos/frames, autoridade TF, política de tempo e matriz de tolerâncias | Decisões registradas antes de ligar drivers físicos; revisão de segurança da bancada |
| **14B — Infraestrutura e aceite offline** | Perfil explícito `real_sensors`, monitor C++, fixtures, replay e CI sem hardware | Configuração inválida/ausente recusada; nenhum componente de tração ou dado simulado apresentado como real |
| **14C — LiDAR isolado** | Driver e `/scan` validados com alvos conhecidos, captura/reassembly, ângulos, alcance e tempo | Parser e semântica do scan aprovados; perdas/scan incompleto não viram espaço livre válido |
| **14D — RGB-D e IMU isoladas** | RGB/depth/CameraInfo, IMU candidata e nuvem opcional, por unidade explícita | Unidades, alinhamento, covariâncias, eixos, frames e limites de USB/CPU medidos |
| **14E — Montagem, tempo e operação conjunta** | Extrínsecas finais, orçamento de banda/latência e diagnóstico de falhas | Conjunto satisfaz limites acordados, inclusive durante gravação e reconexão |
| **14F — Aceite e dados para a Sprint 15** | Ensaios repetidos, bags e manifest de calibração reproduzíveis | Todos os gates físicos aprovados; replay isolado útil e relatório com evidências |

As etapas podem ter software pronto sem aceite físico. Sensor ausente ou sem
manual deixa o gate correspondente pendente; não usar bridge Gazebo ou dado
sintético para satisfazer a prontidão física. A restauração de conectividade
não libera movimento nem reaproveita calibração de outra unidade.

### 14B — Organização, sem novos pacotes por fabricante

Implementação atual: `sensors_health_monitor`, núcleo C++ testável,
`sensors_offline.launch.py`, `replay_sensors.launch.py`, política/QoS de fixture,
gates estáticos e DDS. Os modos usam somente `fixture_*` e namespaces offline,
sem drivers ou calibração físicos. `real_sensors.launch.py` contém uma recusa
explícita antes de iniciar nós. Os itens físicos abaixo permanecem alvo, não
entrega completa de 14B; a parametrização física do URDF foi adiada até 14A.

- **`dgbot_sensors`:** launches Python pequenos por driver e composição,
  YAML por finalidade, código C++ de aquisição/adaptação quando necessário,
  `sensors_health_monitor`, testes e fixtures. Reutilizar o driver oficial da
  câmera; não reimplementar librealsense. Python permanece para launch/testes.
- **`dgbot_description`:** parametrizar a composição de frames para separar
  baseline simulado e montagem física. Preservar CAD/malhas e valores padrão
  de simulação; não duplicar o URDF inteiro em outra pasta.
- **`dgbot_bringup/real_sensors.launch.py`:** entrada de bancada proposta,
  sem habilitar `backend:=real` nos launches de movimento. Reutilizar lock e
  preflight do grafo; recusar `/clock`, produtores concorrentes e configuração
  física implícita. Não inventar `/joint_states`, `/odom` ou TF de localização
  para fazer o RViz/monitor parecer pronto; usar `base_link` como fixed frame.
- **Configuração física:** unidade/NIC/destino/porta e arquivo de calibração
  explícitos, sem IP/serial do AMR no Git. Endpoints sintéticos usam loopback
  e política distinta; não podem ser promovidos a físicos por fallback.
- **Dependências:** preferir pacotes Jazzy compatíveis e fixar versões;
  build de fonte somente quando necessário, em overlay controlado. Não
  misturar SDKs/instalações RealSense nem fazer flash de firmware, reset de
  fábrica ou escrita de calibração persistente automaticamente.

Na inspeção de 28/10, `ros2 pkg prefix` não encontrou `realsense2_camera`,
`realsense2_description` ou `sick_scan_xd` no ambiente ROS consultado. Isso
não identifica dispositivos conectados nem autoriza instalar todos os drivers:
selecionar o LiDAR primeiro e definir as dependências em 14A.

### LiDAR: revisar o legado, não restaurá-lo diretamente

O Python histórico recebia UDP em endereço genérico, aceitava o magic do
pacote e montava scans por wrap angular. Não limitava o trabalho por callback
nem validava origem, versão/modelo e completude de uma volta como exigiremos
agora. A informação de direção era extraída, mas não usada na ordenação.

Se OLEI for confirmado, planejar:

- aquisição com origem/interface permitidas, prazos finitos, buffers e
  processamento limitados; parser puro separado de socket/publicação;
- validação de tamanho, campos, modelo/versão, escala e limites do manual;
  duplicatas, perda, inversão de ordem, reset e rotação incorreta testados;
- uma volta não pode misturar pacotes de ciclos diferentes. Definir cobertura
  mínima, timeout e política de descarte/degradação de scan incompleto;
- não representar pacote ausente/erro como retorno sem obstáculo. Distinguir
  inválido, abaixo do mínimo e sem retorno conforme protocolo/REP-117;
- validar zero angular, sentido e montagem com alvos à frente/esquerda/direita,
  sem assumir `ângulo bruto - 180°` apenas porque o legado usava essa regra;
- respeitar `LaserScan`: stamp da aquisição do primeiro raio, não da publicação;
  `time_increment` vem do intervalo real entre raios. Para rotação uniforme
  documentada, é proporcional ao passo angular sobre a volta completa, não
  `scan_time/(N-1)` do recorte de 270°;
- caracterizar clock do dispositivo, unidade, rollover, reboot e associação ao
  tempo ROS. Se só houver estimativa pelo host, declarar método e incerteza;
  não vender esse valor como latência de aquisição exata.

As 819 amostras do simulador e as 1201 registradas no driver antigo não são
configurações físicas intercambiáveis. Também não herdar seu alcance mínimo,
taxa, porta, offsets ou o protocolo incompleto apenas de um datasheet comercial.

### RGB-D, IMU e TF: proposta para revisão dos contratos

Manter os nomes públicos de imagens/scan e acrescentar, na revisão contratual,
`camera/depth/camera_info`, além da distinção explícita entre depth nativo e
depth alinhado à cor. Cada imagem deve usar a calibração e o frame do seu
próprio fluxo; não publicar imagem alinhada no tópico de depth nativo.

Recomendação de autoridade para o perfil físico:

```text
base_link → camera_link                         robot_state_publisher
                 → frames internos calibrados   realsense2_camera
base_link → lidar_mount_link → laser_frame       robot_state_publisher
```

Isso exige revisar a regra atual que deixa todos os frames de sensores com
o URDF. No perfil físico, omitir do RSP as mesmas arestas internas publicadas
pelo driver; no simulado, manter o baseline atual. Uma alternativa de exportar
extrínsecas para o URDF e desabilitar TF do driver só será usada se a revisão
exigir, sempre ligada à unidade/calibração e sem duas autoridades.

Se a IMU escolhida for a D455, preferir o frame nativo efetivamente publicado
e sua TF calibrada no perfil físico de `imu/data`; propor essa exceção na
revisão contratual, mantendo `imu_link` no simulado. Não trocar apenas o
`header.frame_id` para parecer estar no centro do chassi. Caso se exija
normalização, transformar vetores e covariâncias corretamente, preservando
origem e timestamp. O monitor de localização já permite configurar `imu_frame`;
o perfil real futuro deverá apontar para o frame aprovado.

Validar encoding/escala do depth e geometria da nuvem; aplicar REP-118 quando
usar `16UC1` em mm ou `32FC1` em m. Nunca passar nuvem física pelo
`rgbd_point_cloud_corrector`, cuja rotação corrige somente o Gazebo.
Começar com fluxos essenciais e habilitar alinhamento/nuvem após medir a
carga. Para a IMU candidata, comparar unificação/interpolação de accel/gyro
com os dados de origem; medir atraso, bias, ruído, sinais, gravidade e efeito
térmico/vibração. Sem yaw absoluto fictício ou covariância nula como certeza.

### Saúde, tempo e QoS

As interfaces físicas `sensors/status` (`DiagnosticArray`) e `sensors/health`
(`Trigger`) permanecem propostas para revisão de 14A. A v0.8 dos
[contratos](contracts.md#instrumentação-offline-da-sprint-14) implementa somente
as variantes `/sensors/offline/{status,health}` e `/sensors/replay/{status,health}`,
com nomes de componentes estáveis, origem sintética e estado inicial inválido. O monitor é
passivo, não reinicia drivers em loop nem acessa atuadores. Deve distinguir
dispositivo conectado, dado chegando e medida utilizável.

Validar conteúdo, idade de aquisição/chegada, sequência quando disponível,
unidades, frames, TF no tempo da medida e perfil/calibração. Stamp repetido,
futuro, regressivo ou congelado não renova a validade por haver callback novo.
Publicar taxas/perdas/idade por fluxo, temperatura/USB quando disponíveis e
motivo de degradação. Consumidores também expiram o próprio diagnóstico.
Essa expiração se aplica aos fluxos de medição: `tf_static` e calibração
intrínseca persistente não ficam inválidos apenas porque seu stamp é antigo;
devem corresponder à unidade, ao perfil e à sessão de calibração vigentes.

`real_sensors` usa `use_sim_time=false`; idade de chegada/deadlines usa relógio
monotônico. Sincronismo entre streams da câmera não comprova sincronismo
com LiDAR/host. Medir offset/drift entre domínios de relógio e não supor PTP
ou timestamp de hardware onde o dispositivo/driver não os oferecem.

Verificar compatibilidade QoS entre driver, monitor, RViz e gravador, não só
taxa via CLI. Partir do contrato `sensor_data` e documentar ajustes suportados
por cada driver; usar política adequada de `tf_static` na gravação/reprodução.
Para LiDAR rotativo, separar idade do primeiro raio, janela de aquisição e
atraso adicional: o P95 de 50 ms do Gazebo não é tolerância física aprovada.

### Matriz de falhas, medições e critério de saída

| Ensaio | Evidência exigida |
|---|---|
| UDP truncado/duplicado/fora de ordem, origem errada, scan parcial | Parser limitado; sem volta misturada ou espaço livre inventado; degradação explícita |
| Ethernet/USB removido, processo morto, câmera errada após reconexão | Expiração no prazo acordado, identidade conferida e recuperação observável, sem fallback simulado |
| Clock congelado/regressivo, bag antigo, TF duplicada/incorreta | Invalidez detectada sem trocar stamp por `now()` para esconder a falha |
| IMU estacionária e em poses/rotações conhecidas na bancada apropriada | Bias/ruído/covariância, eixo/sinal, gravidade, ausência de orientação e repetibilidade registrados |
| Alvos de distância/ângulo e RGB-D em posições conhecidas | Erro/range/cobertura, intrínsecas, extrínsecas e alinhamento dentro de tolerâncias acordadas |
| Todos os fluxos + RViz + gravação, disco lento/cheio e CPU sob carga | Throughput, gaps, latências P95/P99, memória e armazenamento caracterizados; IMU/scan não mascarados pela nuvem |

Fechar em 14A, por fluxo: perfil/taxa e faixa aceitável, cobertura mínima,
limites de erro, gaps/perdas, offset/drift, idades P95/P99, timeout de saúde e
recuperação, tolerância TF/calibração e orçamento de CPU/USB/rede/disco.
Limites físicos não serão copiados do simulado. Proposta de repetibilidade:
três sessões independentes, com duração e aquecimento definidos antes do
ensaio; nenhuma tolerância é alterada depois para tornar um resultado aprovado.

Gerar bags curtos por cenário e manifest com revisão Git, unidade/firmware,
drivers/SDK/kernel, calibração, montagem, parâmetros, QoS e política de tempo.
Definir volume/duração antes de gravar RGB-D/nuvens; nada de captura ilimitada
ou `ros2 bag record -a` indiscriminado. Identidades/capturas físicas ficam em
artefatos locais controlados, não nos fixtures públicos da CI.

Replay é offline e isolado do perfil físico, com relógio próprio e allowlist
de tópicos. Não reproduz comandos, diagnósticos de prontidão/armamento ou
serviços; não inicia drivers ao mesmo tempo. Fixtures sintéticos e bags
históricos não viram evidência de montagem atual. CI cobre parser/monitor,
preflight, TF e falhas em loopback/replay, além da regressão simulada existente;
o aceite físico continua sendo um gate manual com relatório separado.

**Saída da sprint:** 14A–14F aprovados, três modalidades físicas selecionadas e
caracterizadas — LiDAR, RGB-D e IMU; a D455 pode prover as duas últimas —,
montagem final e dados
reproduzíveis entregues à Sprint 15. Isso não libera tração ou comprova
conformidade de proteção física; LiDAR de navegação e câmera não se tornam
sensores de segurança certificados por estarem integrados ao ROS.

**Próximo passo físico:** fechar 14A — obter manual/protocolo do OLEI e
firmware/perfis/versões da D455; decidir IMU, TF, tolerâncias e aprovação da
bancada sem torque. A infraestrutura offline não substitui essas decisões nem
libera instalação/início de drivers por suposição.

## Sprint 15 — Localização e navegação reais

**Objetivo:** integrar odometria física, IMU, SLAM/localização e Nav2
holonômico para uma missão A → B → A em área controlada, com rastreabilidade
da estimativa e reação a falhas, sem substituir a proteção física do AMR.

**Estado:** Em execução **offline parcial em 03/11/2026**. Implementados o
contrato sintético v0.9, watchdog C++ de avanço de aquisição, gate offline
travado em falha, cliente C++ com lease/partida explícita, entradas físicas
bloqueadas e benchmark sintético dos planners instalados. O subescopo de
software de 15A e parte de 15B não encerram a sprint; 15C–15G físicos não
foram executados. Procedimento e evidências em
[validação de autonomia](validation/autonomy.md).

Preparação local antes da migração: a primeira prioridade reforça a
rastreabilidade de 15B com snapshots independentes por tentativa, vínculo ao
build aprovado e preflight/lock estrito em `ci-motion-sim`. Não modifica
dinâmica, sensores ou watchdogs, nem encerra as reprovações do gate integrado.
Detalhes em [evidências da CI](development/conventions.md#evidências-independentes-da-ci).

A segunda prioridade amplia a matriz de falhas da missão sintética de 15B,
sem mudar a API v0.9 ou iniciar simulação/hardware: rejeição/erro de action,
prazos, respostas tardias, perda de prontidão, cancelamento recusado e reinício
do cliente. Cobertura e limitações em
[instrumentação sintética](architecture/navigation.md#instrumentação-sintética--execução-parcial-de-15b).
Validação inicial de 06/11: 24 casos de autonomia e 475 estáticos aprovados;
mock geral com 84/85 principais e cinco de bringup aprovados. A falha de
recusa de commissioning motivou uma correção posterior do preflight, sem
ampliar o prazo de descoberta ou remover guards. A nova rodada aprovou
504 estáticos e 86 mock principais, além dos cinco de bringup; as três
reprovações simuladas e os gates físicos permanecem pendentes. Evidências no
[relatório da prioridade 2](validation/autonomy.md#prioridade-2-antes-da-migração--06112026).
Detalhes da [correção de recusa](validation/bringup.md#recusa-de-commissioning-reforçada--06112026).

A prioridade 3 adiciona registro temporal C++ passivo e correlação offline
de relógio, stamps e prontidão, com captura limitada e sem alterar watchdogs.
Os harnesses simulados ficam instrumentados para a próxima rodada no NUC;
isso não encerra suas três reprovações. Procedimento em
[diagnóstico passivo](validation/localization.md#diagnóstico-passivo-e-correlação-temporal).
Validação local: 541 casos estáticos e 91 mock principais aprovados, mais
cinco de bringup; os 29 de autonomia estão incluídos nos 91. Captura e
correlação foram testadas com DDS sintético; integração dos harnesses com
Gazebo continua para o host de simulação. Evidências e limites no
[relatório da prioridade 3](validation/autonomy.md#prioridade-3-antes-da-migração--06112026).

A prioridade 4, em 18/11/2026, acrescenta replay C++ finito do núcleo EKF
oficial com medidas sintéticas em memória, sem DDS, Gazebo, comandos ou
leitura de bags físicos. Máscaras/matrizes e prazos são lidos dos YAMLs
existentes; controle fica desabilitado só na fixture. Não altera TF, tuning
ou watchdogs de produção. O caminho ROS/TF e as três reprovações integradas
continuam pendentes. Procedimento do
[replay numérico](validation/localization.md#replay-sintético-em-memória--pré-nuc)
e [migração para o NUC](development/installation.md#migração-do-dgbot-para-o-nuc).
Aceite local: build de cinco pacotes, 113 casos novos de localização
(incluindo os 17 do replay) e 179 de ferramentas aprovados. Não equivale
a novo aceite geral de CI/DDS/Gazebo. Evidências e versões no
[relatório da prioridade 4](validation/autonomy.md#prioridade-4-antes-da-migração--18112026).

Complemento de 19/11: regressão local em overlay novo aprovou build de sete
pacotes, 620 casos estáticos e 91 mock principais, mais cinco de bringup.
Uma falha de descoberta de pacote arquivado foi corrigida no runner com
escopo explícito `src/`, sem apagar evidências ou afrouxar critérios.
O NUC e os gates Gazebo/físicos não foram executados nesta rodada.
[Resultados e tentativas preservadas](validation/autonomy.md#regressão-local-antes-do-nuc--consolidada-em-19112026).

Em 27/11, a regressão integrada no NUC aprovou os 19 casos de
`ci-simulation` com renderização nativa, incluindo os dois circuitos SLAM e
a missão com 20 kg simulados. Após a revalidação das quatro falhas de mock,
o `ci-mock` completo aprovou 91 casos principais e cinco de bringup. Os gates
físicos de 13/14/15 continuam pendentes.
[Evidências do NUC](validation/autonomy.md#regressão-integrada-no-nuc).

O plano foi registrado em **28/10/2026**, sobre `1cc6f6b`, após estudo das
[fontes técnicas](references.md#estudo-direcionado-à-sprint-15), sem alterar
runtime naquela revisão. A Sprint 13 continua parcial e a 14 possui somente
instrumentação sintética de parte de 14B, não aceite físico.

### Dependências e fronteira de autorização

15A e a preparação **sintética** de 15B podem avançar enquanto se fecham as
dependências. A operação física e os ensaios com movimento de 15C–15G exigem:

- gates físicos da Sprint 13, incluindo revisão de 13A/G0, feedback dos quatro
  encoders, escalas/sinais/geometria, envelopes, ACK, permissivos, reação local
  a falhas e integração do supervisor real aprovados;
- 14A–14F com LiDAR OLEI LR-1BS5H, D455 e fonte de IMU efetivamente
  caracterizados, frames/calibração por unidade, tempo/QoS, perdas e recuperação
  aprovados. Modelos informados não equivalem a drivers ou medições liberados;
- proteção física funcional e procedimento de ensaio independente do ROS,
  com área isolada, responsável, observador, critérios de aborto e retorno
  ao estado sem torque. Não postergar esses requisitos à Sprint 17;
- revisão do footprint/carga, trajetos, cobertura sensorial e limites
  quantitativos antes de cada gate físico. Os 20 kg simulados não são uma
  classe de carga já aprovada para o AMR.

O [inventário da Sprint 14](validation/sensors-inventory.yaml) e as
[pendências industriais](validation/industrial.md#entrega-e-pendências-físicas)
continuam bloqueantes. `real`, `hybrid` e sensores físicos não são liberados
por este plano. Testes sintéticos não podem satisfazer permissivos físicos.

### Base reutilizável e lacunas observadas

| Base atual | Uso na Sprint 15 / cuidado obrigatório |
|---|---|
| EKF de `dgbot_localization` | Reutilizar o filtro oficial, não seus pesos/limites simulados; revisar controle preditivo e calibração temporal |
| `localization_health_monitor` | Avanço de aquisição passou a ser verificado por núcleo C++ testado; callbacks com stamp repetido não renovam chegada. Origem/sessão física e calibração continuam pendentes |
| SLAM Toolbox e exportador de mapas | Reutilizar algoritmo e conceito de bundle; `save_mapping_bundle.py` recusa mapeamento não simulado e precisa de extensão explícita, não remoção do guard |
| AMCL Omni, DWB e costmaps | Referência funcional holonômica; footprint, ruído, metas, margens e limites atuais são do Gazebo |
| `sim_command_gate.cpp` | Exige `backend=sim` e tempo simulado; não convertê-lo em gate físico apagando essa condição |
| `mission_runner.cpp` | Também recusa tempo real; exige núcleo reutilizável com entrada física validada e supervisão de missão |
| `system_supervisor` | Hoje aceita somente mock/sim e não implementa sessão/permissivos de tração real; essa fronteira deve ser fechada na Sprint 13 |
| `sensors_health_monitor` e replay | Aceitam apenas `synthetic-v1`/`fixture_*`; não remapear suas saídas para fingir sensores físicos saudáveis |

### Estratégia técnica recomendada

**Estimação local.** Começar com um EKF planar (`two_d_mode=true`),
`world_frame=odom` e `base_link_frame=base_footprint`. O controlador Mecanum
gera `/odom/raw` a partir do feedback de juntas; não a partir de referências
enviadas. Fundir inicialmente `vx` e `vy` das rodas com `angular_velocity.z`
da IMU, após transformação pelo TF calibrado. Preservar `vy` medido: a
restrição `vy=0` de robôs diferenciais não se aplica ao Mecanum.

Não fundir simultaneamente pose e velocidade derivadas dos mesmos encoders.
Manter yaw/yaw rate das rodas, orientação absoluta e aceleração da IMU fora
do primeiro baseline, reabrindo a seleção somente com ensaio comparativo.
A IMU candidata da D455 não fornece yaw absoluto apenas por unificar accel/gyro;
bias do giroscópio precisa de caracterização própria. O EKF não elimina
automaticamente bias, derrapagem ou erro de escala sistemático.

Proposta inicial física: `use_control=false`, para medir a contribuição das
medições sem herdar o modelo preditivo simulado. Avaliar controle preditivo
depois, somente com resposta dos atuadores identificada e teste A/B. Ganhos,
covariâncias, frequências, filas e timeouts serão fixados a partir de dados
reais; maior confiança no eixo lateral não será presumida por ajuste de YAML.
Saída de EKF frequente não prova correções recentes: monitorar cada entrada.

**Autoridades TF e localização global.** O EKF deve ser o único publisher
de `odom -> base_footprint`; desabilitar o TF de odometria do controlador.
SLAM durante mapeamento **ou** AMCL durante navegação será a única autoridade
de `map -> odom`. Não devolver a pose AMCL/SLAM ao mesmo EKF local sem uma
nova análise de correlação e arquitetura. Correções globais não devem resetar
a continuidade de `odom`; reinício do EKF exige inibição e procedimento explícito.

Preferência inicial: SLAM Toolbox para criar o mapa e AMCL com
`nav2_amcl::OmniMotionModel` para localizar no raster aprovado. Localização
pelo grafo SLAM é alternativa condicionada a comparação e revisão, nunca
segunda autoridade simultânea. Pose inicial precisa de referência/covariância
válidas: não herdar `(0,0,0)` do spawn nem a última pose de outra sessão.
Convergência com covariância pequena, sozinha, não comprova localização correta.

**Planejamento e controle.** Manter DWB holonômico como candidato inicial de
controle, com X/Y positivos e negativos, limite da norma planar e envelope
acoplado das quatro rodas compatíveis com a Sprint 13. Não importar parâmetros
que silenciem a lateralidade nem introduzir um segundo controlador de rodas.

Comparar em 15B o NavFn atual com **Smac State Lattice e primitivas omni**,
candidato preferencial de estudo para o footprint não circular. NavFn planeja
em 2D e não resolve por si só colisões orientadas do polígono completo;
Lattice só será escolhido após conferir primitivas/resolução, lateralidade,
ré/rotação permitidas, footprint e custo de CPU na versão Jazzy instalada.
Não usar seu conjunto Ackermann padrão por omissão. Congelar a escolha antes
de 15F. MPPI Omni fica como alternativa se um benchmark justificar a troca,
não como mudança simultânea obrigatória durante a primeira integração física.

Medir footprint com sensores/carga/saliências, envolvente de rotação e folgas
reais. Validar costmaps local/global, inflation e colisões de trajetória; uma
rota global válida não garante passagem do AMR em corredor estreito. Partir
de ambiente conhecido, sem permitir unknown por conveniência. Medir também
buracos de cobertura, obstáculos fora do plano do LiDAR, auto-oclusões e pontos
cegos laterais/traseiros. Máscara de chassi e ausência de retorno não criam
observação de espaço livre.

Avaliar o velocity smoother em malha fechada somente se a odometria tiver
taxa/latência adequadas; não presumir que `CLOSED_LOOP` seja sempre superior.
Compatibilizar limites, deadbands e saturações de Nav2, safety, controlador,
CLP e drives. O smoother/Collision Monitor não pode renovar a validade de uma
intenção expirada ou mascarar a morte do produtor original; testar timestamps
e chegada em cada fronteira, inclusive a opção de restamping do Jazzy.

**Cadeia operacional proposta**, ainda não implementada para o físico:

```text
Nav2/behaviors -> smoother -> Collision Monitor -> gate de navegação físico
  -> cmd_vel/nav -> dgbot_safety -> cmd_vel/safe -> Mecanum -> backend aprovado
                                               supervisor -> sessão/enable do drive
```

Preservar `TwistStamped` em `base_footprint` e `dgbot_safety` como autoridade
única da saída segura. O gate físico exige proveniência de entradas, aquisição
atual, TF/calibração, localização, costmaps/lifecycle, permissivos e estado
do drive válidos; diagnósticos latched também precisam expirar no consumidor.
Não pode aceitar `fixture_*`, ground truth, `/clock` de bag ou fallback mock.

`auto_arm=false`, fonte de teste bloqueada e missão desabilitada serão
propostas obrigatórias para os novos perfis físicos. Configurar/ativar nós
Nav2 não habilita torque. Solicitação operacional, enable confirmado e
comando novo são passos distintos; recuperação de sensor/USB/CLP não rearma.
Collision Monitor é defesa adicional, não E-stop certificado. Zonas e
timeouts precisam refletir aquisição, pior latência medida, frenagem/carga
e cobertura por direção; não copiar a caixa ou os 50 ms do Gazebo.

Inicialmente permitir apenas recuperação sem deslocamento, cancelamento e
replanejamento autorizado. `Spin`, `BackUp`, limpeza de costmap e retomada
automática do BT atual exigem revisão física: limpar obstáculos não confirma
que desapareceram, e ré/rotação não são seguras onde não há cobertura aprovada.

### Etapas e gates de execução

| Etapa | Entrega | Gate de saída |
|---|---|---|
| **15A — Contratos e critérios** | Matriz de prontidão por modo, revisão de API/TF/tempo, perfil físico, footprint/carga, condições de operação e tolerâncias | Revisão documentada; dependências físicas identificadas sem aprovação presumida |
| **15B — Infraestrutura e aceite offline** | Núcleos C++ de monitor/gate/missão, composição separada, fixtures/replay, benchmark de planner e regressão mock/sim | Falhas, origem e combinações inválidas recusadas; nenhuma atuação física; pendências 13/14 continuam bloqueadas |
| **15C — Odometria e EKF físicos** | Odometrias bruta/fundida comparadas, IMU calibrada, TF local único e política de reinício | Gates físicos prévios aprovados; ensaios por eixo/combinados com referência externa, sem drift/erros acima dos limites acordados |
| **15D — SLAM e mapa físico** | Mapeamento conduzido sob controle manual aprovado, fechamento de loop, exportação e reload | Mapa medido/revisado, fronteiras/cobertura verificadas, hashes e calibração vinculados; não aprovado automaticamente pelo salvamento |
| **15E — Localização em mapa** | AMCL Omni, inicialização explícita, perda/relocalização com base inibida | Repetibilidade e consistência scan/map/TF aprovadas em múltiplas poses e reinícios; sem SLAM concorrente |
| **15F — Navegação controlada** | Planejamento primeiro sem atuação; depois metas individuais, lateralidade/rotação e obstáculos sob liberação | Planner/controller escolhidos e envelopes aprovados; parada/inibição e folgas passam antes de missão automática |
| **15G — Missão e entrega** | A → B → A, lease de missão, cancelamento, reinício e matriz de falhas | Repetições e cenários de falha aprovados; evidências revisadas e entrega à Sprint 17, sem declaração de certificação |

Cada gate físico começa com revisão da bancada/área e das configurações da
sessão. Falha exige investigação; não aumentar tolerâncias depois do ensaio
para torná-lo aprovado. SLAM/Nav2 não são ferramentas de identificação de
sentido de motor ou de teste inicial de permissivos industriais.

### Organização prevista e trabalho offline permitido

Reutilizar os pacotes existentes, sem diretórios/READMEs por etapa. Os nomes
de arquivos abaixo são propostas, **não recursos executáveis já disponíveis**:

| Domínio | Trabalho previsto |
|---|---|
| `dgbot_localization` | `config/ekf_real.yaml`, SLAM/filtro físicos separados, monitor com avanço de aquisição e perfil de replay; composição local e exportador físico explicitamente validados |
| `dgbot_navigation` | `config/nav2_real.yaml`, BT físico restritivo, matriz de footprint/carga e missão ligada ao mapa; núcleo C++ de gate e cliente de missão com política física própria |
| `dgbot_bringup` | Entradas físicas de localização, mapeamento, navegação e missão separadas; preflight, sessão/armamento e shutdown aprovados, sem apagar os guards de simulação |
| `dgbot_safety`, hardware e sensores | Consumir os contratos físicos aprovados de 13/14; alterações necessárias retornam à revisão do domínio, sem drivers duplicados no pacote de navegação |
| `maps/`, `docs/validation/`, `scripts/` | Bundles sim/real distintos, dados locais controlados, relatório/manifest e atalhos Make somente após implementação/aceite dos respectivos perfis |

Runtime e supervisão próprios em C++; launches Python. Python continua
permitido para testes, análise finita e exportação, não para substituir
drivers/controle por conveniência. Não criar `dgbot_interfaces` sem necessidade
contratual comprovada. A v0.9 acrescenta somente contratos sintéticos de
autonomia; APIs físicas novas só entram em revisão futura, antes da
implementação correspondente. Os arquivos físicos propostos acima ainda
não são perfis operacionais; launches `*_real` implementam apenas recusas.

15B pode testar núcleo de validação, monitores e estado com dados sintéticos,
em grafo isolado, sem iniciar drivers. Replay de dados físicos requer extensão
revisada do contrato de provenance/allowlist, após os gates de captura da
Sprint 14: o replay atual aceita **apenas bags sintéticos de sensores**, sem
odometria real ou TF de localização. Na futura reprodução de EKF, consumir
medições e TF estático e regenerar `odom -> base_footprint`; não reproduzir
também a saída/TF do filtro avaliado. Resultado de SLAM/AMCL gravado não vira
entrada autorreferente de validação nem prontidão física.

### Medições, falhas e evidências exigidas

| Área | Ensaio / critério a preencher e congelar em 15A |
|---|---|
| Odometria/EKF | Erro longitudinal/lateral/angular e drift por distância/tempo; trajetória externa independente; vieses, covariâncias e continuidade em parada, retomada e reinício |
| Mapa/AMCL | Escala/distâncias conhecidas, fechamento de loop, erro de pose e tempo de convergência/relocalização, simetria/ambiguidade de corredores e mapa errado |
| Nav2 holonômico | Frente/trás, lateral, diagonal, rotação e combinação; erro de meta/yaw, folga mínima do polígono, ausência de oscilação e limites por eixo/vetor/roda |
| Tempo/recursos | Idade/jitter P95/P99 e máximos observados de aquisição/TF/comando, deadlines de detecção, CPU/memória/rede/disco e efeito da gravação |
| Proteção operacional | Distância/tempo de parada medidos por condição de carga/piso/direção, cobertura e resultado de cada falha, revisados pelos responsáveis |
| Repetibilidade | Proposta: três sessões independentes, com aquecimento/duração definidos antes, nas classes de carga/piso efetivamente aprovadas; não herdar os cenários de 0/20 kg do simulador |

Ensaiar primeiro em fixtures: perda/congelamento de encoder/IMU/scan,
stamp repetido/regressivo/futuro, publisher duplicado, TF divergente,
salto/reset do EKF, mapa/calibração trocados, costmap/lifecycle indisponível,
USB/TCP interrompido, restart do CLP, atraso de ACK e excesso de comandos.
No físico, repetir apenas falhas e procedimentos aprovados para a área/energia
do ensaio; desconhecimento de estado implica inibição, não confirmação de parada.

Acrescentar morte do cliente de missão com goal ainda ativo, morte do gate,
supervisor ou produtor, cancelamento sem resposta e shutdown sem confirmação.
Exigir **lease operacional explícita da missão**, acompanhada independentemente
pelo supervisor/gate: o action server pode continuar executando a meta mesmo
sem o cliente. Sua API e temporização precisam de revisão em 15A; sucesso
de `cancel` ou de serviço não prova parada física. Não permitir retomada
automática após recuperação, troca de mapa, reinício ou falha latched.

Waypoints A/B pertencem ao mapa físico versionado, nunca às coordenadas do
world ou aos waypoints de `sim-v001`. Cada meta deve caber com o footprint e
folgas aprovadas; `SUCCEEDED` só é um resultado do action server, não medição
externa de erro final nem prova de rodas paradas.

Preservar revisão/dirty/hashes, versões, arquivos efetivos de parâmetros,
calibração/unidade, mapa/footprint/carga, QoS/tempo, bags limitados e resumo
por cenário. Raster YAML/PGM e grafo SLAM têm finalidades distintas; manter
ambos quando exigidos, com exportação/reload e aprovação humana. Não sobrescrever
o mapa aprovado nem versionar plantas/capturas/identidades sem revisão de acesso.

**Saída da sprint:** gates 15A–15G aprovados; perfil físico sem bypass, estimativa,
mapa/localização e missão reproduzíveis nas condições liberadas, com recuperação
documentada e evidência de parada revisada. Não libera operação produtiva,
docking, cloud, navegação 3D ou certificação de proteção física; o comissionamento
operacional completo continua na Sprint 17.

**Primeiro passo de execução:** 15A e preparação sintética de 15B: fechar a
matriz de contratos/aceite e desenhar os núcleos C++/testes sem abrir endpoints
físicos. Em paralelo, concluir os gates pendentes de 13/14; nenhuma execução
física de navegação começa apenas porque o planejamento está pronto.

**Entrega parcial de 03/11:** núcleo compartilhado `Acquisition`,
`offline_navigation_guard`, `offline_mission_runner`, launch/Make offline,
testes de action/lease/aquisição e probe de NavFn/Lattice Omni sobre mapas
hipotéticos. O `nav2_sim.yaml`, os guards sim-only e o modelo/TF do robô
permanecem preservados. Não houve promoção de fixtures, replay de dados
físicos, exportação de mapa real ou homologação de planner/footprint/carga.
A bancada offline passou nos 12 casos. O timeout inicial de 100 s de parede
da localização foi corrigido por orçamento simulado com tetos de parede e
detecção de congelamento; trajetórias e falhas/reinício passaram sem mudar
limites de dinâmica. A consolidação de **06/11/2026**, com execuções de 03/11,
registra 438 casos estáticos, 73 + 5 mock e 22 medições de movimento aprovados.
A rodada integrada nativa daquela consolidação ficou em **16/19**, com
reprovações nos dois circuitos SLAM e na missão Nav2 com 20 kg simulados por
perda de prontidão.
Um caso SLAM posterior passou isoladamente, com duas voltas, exportação e
recarga. A regressão integrada no NUC aprovou os 19 casos em 27/11. Os gates
físicos continuam pendentes.
[Consolidação de 06/11](validation/autonomy.md#revalidação-local--consolidada-em-06112026).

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
| Fonte de IMU, versão driver/SDK e perfis físicos dos sensores | Sprint 14A |
| Autoridade TF interna da câmera e frame físico de `imu/data` | Sprint 14A, antes de alterar os contratos/URDF |
| Tempo, QoS, calibração e orçamentos de qualidade/banda dos sensores | Sprint 14A, antes dos ensaios 14C–14F |
| Mapa oficial do CLP e backend industrial | Sprint 12 |
| Divisão da cinemática ROS/CLP e protocolo coerente dos quatro eixos | Sprint 13A, antes do backend de escrita |
| Modo/PDO dos drives, permissivos, limites e orçamento de parada | Sprint 13A; antes de qualquer ensaio físico correspondente |
| Tolerâncias quantitativas de cada ensaio | Antes do aceite da sprint correspondente |
