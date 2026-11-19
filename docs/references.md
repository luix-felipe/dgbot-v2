# Referências Técnicas

Este catálogo orienta pesquisa, implementação e revisão do DGBOT-V2. Uma fonte
didática pode ensinar uma solução, mas não define por si só a API, a segurança
ou a compatibilidade do projeto.

## Ordem de autoridade

Quando duas fontes divergirem, adotar esta ordem:

1. documentação da distribuição ROS 2 Jazzy e API da versão instalada;
2. documentação oficial do Gazebo Harmonic e dos pacotes utilizados;
3. manuais aprovados do hardware físico;
4. contratos e decisões versionados neste repositório;
5. exemplos de fabricantes, tutoriais e projetos de terceiros.

Todo exemplo externo deve ser adaptado e validado no Jazzy/Harmonic. Não se
copiam parâmetros físicos, nomes de juntas, ganhos, limites, frames ou regras
de safety de outro robô.

## Fontes primárias

| Fonte | Uso no DGBOT-V2 |
|---|---|
| [ROS 2 Jazzy](https://docs.ros.org/en/jazzy/) | APIs fundamentais, launch, URDF, TF, QoS e ferramentas |
| [Modbus: especificações oficiais](https://www.modbus.org/modbus-specifications) | Funções de leitura, endereçamento PDU e respostas de exceção; não define o mapa do Delta |
| [libmodbus: API](https://libmodbus.org/reference/) | Transporte da Sprint 12, FC03/FC04 e timeout de resposta; versão instalada conferida 3.1.10 |
| [ros2_control Jazzy](https://control.ros.org/jazzy/) | hardware interfaces, controller manager e controladores |
| [Componente de hardware ros2_control Jazzy](https://control.ros.org/jazzy/doc/ros2_control/hardware_interface/doc/writing_new_hardware_component.html) | Plugin `SystemInterface`, lifecycle e testes de carga do backend real; conferir assinaturas nos headers instalados |
| [Hardware assíncrono ros2_control Jazzy](https://control.ros.org/jazzy/doc/ros2_control/hardware_interface/doc/asynchronous_components.html) | Separar I/O de maior latência do ciclo de controle; validar API e temporização na versão instalada |
| [Erros de read/write no Jazzy](https://control.ros.org/jazzy/doc/ros2_control/hardware_interface/doc/handling_errors_during_read_write.html) | Retorno de erro e lifecycle; não substitui proteção local quando o ROS perde comunicação |
| [CiA 402 — CAN in Automation](https://www.can-cia.org/can-knowledge/cia-402-series-canopen-device-profile-for-drives-and-motion-control) | Máquina de estados, controlword/statusword e PDO; modos e objetos efetivos dependem dos manuais/EDS dos drives |
| [libmodbus: escrita de múltiplos registradores](https://libmodbus.org/reference/modbus_write_registers/) | FC16 e retorno da API; não define ACK de aplicação pelo programa do CLP |
| [Mecanum Drive Controller Jazzy](https://control.ros.org/jazzy/doc/ros2_controllers/mecanum_drive_controller/doc/userdoc.html) | API `TwistStamped`, juntas, cinemática e odometria Mecanum |
| [gz_ros2_control Jazzy](https://control.ros.org/jazzy/doc/gz_ros2_control/doc/index.html) | backend de juntas para Gazebo Harmonic |
| [Nav2](https://docs.nav2.org/) | navegação, lifecycle, costmaps, behavior trees e ações |
| [Gazebo Harmonic](https://gazebosim.org/docs/harmonic/getstarted/) | SDF, física, sensores, plugins e integração com Gazebo |
| [Exemplo oficial Mecanum — Gazebo Sim 8](https://github.com/gazebosim/gz-sim/blob/gz-sim8/examples/worlds/mecanum_drive.sdf) | Contato de ordem reduzida: esfera, atrito anisotrópico e `fdir1` no chassi; adaptação conceitual consultada em 17/09/2026, sem incorporar seu plugin de drive ou malhas |
| [Conversor URDF/SDF — sdformat 14](https://github.com/gazebosim/sdformat/blob/sdf14/src/parser_urdf.cc) | Collision blobs preservam atributos de superfície; conversão coberta por teste local |
| [Gazebo Sim 8 OdometryPublisher](https://gazebosim.org/api/sim/8/classgz_1_1sim_1_1systems_1_1OdometryPublisher.html) | ground truth de pose do modelo sem criar autoridade TF no ROS |
| [Sensores no Gazebo Harmonic](https://gazebosim.org/docs/harmonic/sensors/) | sistemas de mundo, LiDAR e publicação de dados simulados |
| [ros_gz_bridge Jazzy](https://docs.ros.org/en/jazzy/p/ros_gz_bridge/) | mapeamento de mensagens e bridges ROS ↔ Gazebo |
| [ros_gz_sim Jazzy](https://docs.ros.org/en/jazzy/p/ros_gz_sim/) | spawn, launches e exportação de caminhos de recursos |
| [REP-103](https://github.com/ros-infrastructure/rep/blob/master/rep-0103.rst) | unidades e convenções de eixos/frames |
| [REP-105](https://github.com/ros-infrastructure/rep/blob/master/rep-0105.rst) | frames de plataformas móveis e autoridades TF |
| [LaserScan Jazzy](https://github.com/ros2/common_interfaces/blob/jazzy/sensor_msgs/msg/LaserScan.msg) | semântica angular, frame e unidades do LiDAR 2D |
| [Image Jazzy](https://docs.ros.org/en/jazzy/p/sensor_msgs/msg/Image.html) | frame óptico, timestamp e representação de imagens |
| [SLAM Toolbox Jazzy](https://docs.ros.org/en/ros2_packages/jazzy/api/slam_toolbox/) | mapeamento, localização e serviços de mapa |
| [Launch async SLAM Toolbox Jazzy](https://github.com/SteveMacenski/slam_toolbox/blob/jazzy/launch/online_async_launch.py) | lifecycle/autostart e seleção explícita de parâmetros; consultado em 17/09/2026 |
| [Mapper SLAM Toolbox 2.8.5](https://github.com/SteveMacenski/slam_toolbox/blob/2.8.5/lib/karto_sdk/src/Mapper.cpp) | Otimização automática após fechamento de loop; versão instalada conferida em 17/09/2026 |
| [CeresSolver SLAM Toolbox 2.8.5](https://github.com/SteveMacenski/slam_toolbox/blob/2.8.5/solvers/ceres_solver.cpp) | Relatórios de custo/CONVERGENCE usados como evidência de otimização |
| [LaserScanBoxFilter oficial](https://github.com/ros-perception/laser_filters/blob/ros2/include/laser_filters/box_filter.h) | Máscara geométrica de retornos próprios; API conferida nos headers da versão instalada 2.0.10 |
| [Nav2 map I/O 1.3.13](https://github.com/ros-navigation/navigation2/blob/1.3.13/nav2_map_server/src/map_io.cpp) | raster trinary, origem, resolução e limiares de recarregamento; consultado em 17/09/2026 |
| [robot_localization Jazzy](https://docs.ros.org/en/ros2_packages/jazzy/api/robot_localization/) | EKF, frames, variáveis fundidas e covariâncias |
| [Configuração oficial robot_localization 3.8.3](https://github.com/cra-ros-pkg/robot_localization/blob/3.8.3/params/ekf.yaml) | Entrada `use_control` na predição, timeout e limites/ganhos de resposta; versão instalada consultada em 17/09/2026 |
| [API Ekf 3.8.4](https://github.com/cra-ros-pkg/robot_localization/blob/3.8.4/include/robot_localization/ekf.hpp) e [RosFilter 3.8.4](https://github.com/cra-ros-pkg/robot_localization/blob/3.8.4/src/ros_filter.cpp) | Replay C++ sintético em memória antes do NUC, conferido com headers e biblioteca instalados em 18/11/2026. Biblioteca BSD-3-Clause ligada, sem copiar o algoritmo; não executa nem valida o wrapper ROS/TF |
| [Guia oficial de configuração do robot_localization](https://github.com/cra-ros-pkg/robot_localization/blob/rolling-devel/doc/configuring_robot_localization.rst) | Evitar duplicar pose/velocidade dos encoders e selecionar variáveis no frame correto |

Antes de usar uma interface, conferir a documentação da versão instalada. Um
nome comum como `cmd_vel` pode ser apenas convenção, enquanto uma interface
como `<controller_name>/reference` pertence à API específica do controlador.

## Projetos de referência estudados

Revisão documental e estática em **23/10/2026**. Foram consultados o índice e
as páginas didáticas da Yahboom, capítulos selecionados de Zero to Robot e,
nos workspaces, manifests, launches, configurações e código selecionado
abaixo. Não foram executados scripts de instalação, builds ou simulações
externos; resultados declarados pelos autores não são resultados de testes
do DGBOT.

Os links de código abaixo fixam a revisão consultada; os branches de origem
(`main` ou `jazzy`) podem evoluir.

| Projeto / revisão consultada | Base identificada | Aplicação no DGBOT |
|---|---|---|
| [Yahboom ROSMASTERX3 — `8783d6853e0f`](https://github.com/YahboomTechnology/ROSMASTERX3/tree/8783d6853e0fec7cdc25e133aea211dc52688d20) | Material didático Mecanum; portal ROS 2 inclui Humble e repositório também referencia Foxy | Aprendizado de cinemática, encoders, sensores e estimação |
| [amr_nav_ws — `b2b78d62afa1`](https://github.com/srinivasraovenna1-ctrl/amr_nav_ws/tree/b2b78d62afa1756c20596b77e85c925053b10cbf) | Humble, Gazebo Classic, tração diferencial | Exemplo pequeno de descrição → simulação → SLAM/Nav2 |
| [ros2_amr_mecanumbot — `385b761c8c96`](https://github.com/Trkkhrmn/ros2_amr_mecanumbot/tree/385b761c8c96757d2cade890c105f1dbfe187ed4) | Humble, Gazebo Classic 11, Mecanum; Jetson/STM32 via UART | Comparação de cinemática, testes, missões e separação do hardware |
| [ROS 2: Zero to Robot — `d9d7c81e913d`](https://github.com/Pouya-Mansournia/ros2-zero-to-robot-fa/tree/d9d7c81e913d2252eb5f5b7944afcf4afcc62fcb) | Livro em persa, Jazzy e Gazebo moderno; ARCHO diferencial | Trilha de aprendizado de arquitetura, controle, localização e operação |
| [Linorobot2 / `jazzy` — `f6b0bd0350c4`](https://github.com/linorobot/linorobot2/tree/f6b0bd0350c4a9d6b815ef4bb5c701a1e5129711) | Jazzy, Gazebo Sim, bases 2WD/4WD/Mecanum e hardware micro-ROS | Comparação de integração, descrição parametrizada, sensores e EKF |

### Yahboom ROSMASTER X3

- [Portal de estudo ROSMASTER X3](https://www.yahboom.net/study/ROSMASTER-X3)
- [Repositório ROSMASTERX3](https://github.com/YahboomTechnology/ROSMASTERX3)

#### Conteúdo útil e pontos de entrada

- cinemática de rodas Mecanum;
- controle de motores, leitura de encoders e PID;
- CAN, IMU, LiDAR e câmera de profundidade;
- organização de URDF, TF, launch, SLAM e navegação;
- exemplos de integração em um robô omnidirecional completo.

O [índice ROS 2 no GitHub](https://github.com/YahboomTechnology/ROSMASTERX3/tree/8783d6853e0fec7cdc25e133aea211dc52688d20/04.X3-ROS2-Tutorials)
é predominantemente uma coleção de PDFs, não um workspace ROS 2 pronto para
`colcon build`. O portal distribui código e imagens também por downloads
externos; esses arquivos não foram auditados nesta revisão.

A página de [estimação de estado](https://www.yahboom.net/study/ROSMASTER-X3/7265/)
explica a cadeia driver → odometria bruta, filtragem de IMU e EKF. Serve para
entender a separação entre medição e estimação, não para importar covariâncias
ou adicionar filtros sem avaliar o sensor do DGBOT. Os cursos de hardware e
controle são pontos de partida para estudar encoders, PID e calibração.

#### Restrições

- o curso ROS 2 declara instalação do Humble, não Jazzy;
- o repositório também referencia Foxy e hardware Yahboom específico;
- drivers, firmware, tópicos e frames pertencem ao ROSMASTER X3;
- nenhum arquivo de licença foi identificado na árvore consultada em
  23/10/2026; downloads externos exigem verificação própria de licença;
- a existência de um curso de CAN não comprova compatibilidade CANopen/CiA 402
  nem aprova o mapa Modbus do nosso CLP.

Por isso, usar a Yahboom para entendimento, comparação arquitetural e casos de
teste. Não copiar código para o DGBOT sem identificar licença e origem. Quando
uma ideia for reimplementada, registrar o link consultado e escrever testes
contra os contratos locais.

### srinivasraovenna1-ctrl/amr_nav_ws

- [Repositório amr_nav_ws](https://github.com/srinivasraovenna1-ctrl/amr_nav_ws)
- [Descrição e plugin de movimento](https://github.com/srinivasraovenna1-ctrl/amr_nav_ws/blob/b2b78d62afa1756c20596b77e85c925053b10cbf/src/amr_bot_description/urdf/gazebo_control.xacro)
- [Configuração Nav2](https://github.com/srinivasraovenna1-ctrl/amr_nav_ws/blob/b2b78d62afa1756c20596b77e85c925053b10cbf/src/amr_bot_navigation/config/nav2_params.yaml)

Útil para estudar a separação entre descrição, simulação e navegação, além do
uso de SLAM Toolbox, costmaps, RViz e envio de objetivos. É uma referência de
integração didática, **não de cinemática Mecanum**:

- o XACRO usa `libgazebo_ros_diff_drive.so`, duas juntas motrizes e publicação
  de TF de odometria pelo plugin;
- o Nav2 usa `DifferentialMotionModel`, DWB com `max_vel_y: 0.0` e velocity
  smoother com componente lateral nula;
- o [instalador](https://github.com/srinivasraovenna1-ctrl/amr_nav_ws/blob/b2b78d62afa1756c20596b77e85c925053b10cbf/setup_dependencies.sh)
  solicita pacotes Humble e `gazebo_ros`, não Jazzy/Harmonic;
- não foi identificado arquivo de licença na árvore; o
  [manifest da simulação](https://github.com/srinivasraovenna1-ctrl/amr_nav_ws/blob/b2b78d62afa1756c20596b77e85c925053b10cbf/src/amr_bot_gazebo/package.xml)
  ainda contém `TODO: License declaration`.

No DGBOT, preservar movimento lateral, controlador oficial Mecanum, backend
`gz_ros2_control` e autoridade TF do EKF nos perfis com localização. Não copiar
o torque de simulação, raio, footprint, limites ou YAML de navegação desse
modelo. Uso apenas conceitual enquanto a licença não estiver esclarecida.

### Trkkhrmn/ros2_amr_mecanumbot

- [Repositório ros2_amr_mecanumbot](https://github.com/Trkkhrmn/ros2_amr_mecanumbot)
- [README da revisão estudada](https://github.com/Trkkhrmn/ros2_amr_mecanumbot/blob/385b761c8c96757d2cade890c105f1dbfe187ed4/README.md)
- [Licença MIT](https://github.com/Trkkhrmn/ros2_amr_mecanumbot/blob/385b761c8c96757d2cade890c105f1dbfe187ed4/LICENSE)

É uma referência de projeto próxima pela base Mecanum. Oferece separação
entre descrição, controle, navegação, simulação, bridge físico e gerenciador de
missão. O README declara autonomia validada em Gazebo; no robô físico, apenas
demonstrações de teleoperação e elevador. Isso não comprova navegação autônoma
física nem segurança industrial.

#### O que estudar

- [Nó C++ de movimento](https://github.com/Trkkhrmn/ros2_amr_mecanumbot/blob/385b761c8c96757d2cade890c105f1dbfe187ed4/src/mecanum_control/src/mecanum_drive_node.cpp)
  e [testes de cinemática](https://github.com/Trkkhrmn/ros2_amr_mecanumbot/blob/385b761c8c96757d2cade890c105f1dbfe187ed4/src/mecanum_control/test/test_kinematics.cpp):
  frente/trás, lateral, rotação, transformação inversa/direta e saturação que
  preserva proporções. Usar como comparação de casos, não como substituto do
  `mecanum_drive_controller` oficial.
- [Configuração Nav2](https://github.com/Trkkhrmn/ros2_amr_mecanumbot/blob/385b761c8c96757d2cade890c105f1dbfe187ed4/src/mecanum_navigation/config/nav2_params.yaml):
  modelo `OmniMotionModel` no AMCL e configuração de costmaps. A escolha de um
  modelo omni no AMCL, sozinha, não demonstra navegação lateral; o controlador
  local configurado é Regulated Pure Pursuit, diferente do DWB do DGBOT.
- [Máquina de estados](https://github.com/Trkkhrmn/ros2_amr_mecanumbot/blob/385b761c8c96757d2cade890c105f1dbfe187ed4/src/mecanum_task_manager/mecanum_task_manager/state_machine.py):
  transições explícitas entre missão, erro e recuperação. QR e elevador são
  ideias futuras, não requisitos adicionados ao escopo atual.
- [Protocolo UART](https://github.com/Trkkhrmn/ros2_amr_mecanumbot/blob/385b761c8c96757d2cade890c105f1dbfe187ed4/hardware/docs/PROTOCOL.md):
  separação de comando, telemetria e timeout; não é o transporte industrial
  escolhido para o DGBOT.

#### Divergências e cuidados

- o [launch de simulação](https://github.com/Trkkhrmn/ros2_amr_mecanumbot/blob/385b761c8c96757d2cade890c105f1dbfe187ed4/src/mecanum_simulation/launch/gazebo.launch.py)
  usa `gazebo_ros`, `spawn_entity.py` e `GAZEBO_MODEL_PATH` do Gazebo Classic;
  não deve ser transportado diretamente para Harmonic;
- o controle próprio recebe `geometry_msgs/msg/Twist` e publica velocidades
  em `Float64MultiArray`; o DGBOT mantém `TwistStamped`, arbitragem de safety
  e interfaces de juntas do `ros2_control`;
- o nó C++ lê as quatro primeiras velocidades de `JointState` por posição,
  sem resolver nomes: não adotar essa suposição de ordem no DGBOT;
- o YAML Nav2 contém `use_collision_detection: false` no controlador local;
  não transportar essa desativação nem interpretar costmaps como safety físico;
- o [bridge Python](https://github.com/Trkkhrmn/ros2_amr_mecanumbot/blob/385b761c8c96757d2cade890c105f1dbfe187ed4/src/mecanum_hw_bridge/mecanum_hw_bridge/hw_bridge_node.py)
  possui timeout, mas responde sucesso aos serviços do elevador sem confirmar
  atuação física; o [controle STM32](https://github.com/Trkkhrmn/ros2_amr_mecanumbot/blob/385b761c8c96757d2cade890c105f1dbfe187ed4/hardware/stm32/Core/motor_lift_stub.c)
  ainda é stub. Não equivale a um backend físico completo;
- a [CI](https://github.com/Trkkhrmn/ros2_amr_mecanumbot/blob/385b761c8c96757d2cade890c105f1dbfe187ed4/.github/workflows/ci.yml)
  inclui testes de cinemática e parser em host, mas exclui o pacote de simulação
  do build; não representa aceite integrado no Gazebo ou no hardware;
- qualquer reutilização deve preservar os avisos MIT aplicáveis e verificar
  separadamente dependências e assets de terceiros. Nenhum código foi copiado
  nesta inclusão de referências.

### Pouya Mansournia — ROS 2: Zero to Robot

- [Repositório educacional](https://github.com/Pouya-Mansournia/ros2-zero-to-robot-fa)
- [Livro online e índice dos 20 capítulos e dois apêndices](https://pouya-mansournia.github.io/ros2-zero-to-robot-fa/)
- [Licença CC BY 4.0](https://github.com/Pouya-Mansournia/ros2-zero-to-robot-fa/blob/d9d7c81e913d2252eb5f5b7944afcf4afcc62fcb/LICENSE)
- [Metadados de citação](https://github.com/Pouya-Mansournia/ros2-zero-to-robot-fa/blob/d9d7c81e913d2252eb5f5b7944afcf4afcc62fcb/CITATION.cff)

Livro de Pouya Mansournia, escrito em persa (Farsi), organizado em torno do
AMR ARCHO. A versão declarada em `CITATION.cff` é 1.0.0. É uma referência
didática mais alinhada à nossa distribuição: os capítulos de simulação usam
Jazzy, `gz_ros2_control/GazeboSimSystem` e `ros_gz_sim`, não Gazebo Classic.
O repositório contém páginas HTML e imagens, não um workspace executável.
O modelo complementar citado pelo autor está em outro repositório e não foi
auditado nesta inclusão.

#### Trilha útil para o DGBOT

- Capítulos 1–6: fundamentos, comunicação, URDF/XACRO, TF2 e RViz; usar o
  índice como roteiro de estudo e o apêndice A como entrada para CAD → URDF.
- [Capítulos 7–8: simulação e controle](https://github.com/Pouya-Mansournia/ros2-zero-to-robot-fa/blob/d9d7c81e913d2252eb5f5b7944afcf4afcc62fcb/08-ros2-control.html):
  interfaces de comando/estado, controller manager, unidades e separação
  entre controlador e backend.
- [Capítulo 9: odometria e EKF](https://github.com/Pouya-Mansournia/ros2-zero-to-robot-fa/blob/d9d7c81e913d2252eb5f5b7944afcf4afcc62fcb/09-odometry-sensor-fusion.html):
  seleção de variáveis, covariâncias, timestamps e inspeção da saída filtrada.
- Capítulos 10–12: roteiro de SLAM, Nav2, behavior trees e lifecycle;
  [capítulo 18](https://github.com/Pouya-Mansournia/ros2-zero-to-robot-fa/blob/d9d7c81e913d2252eb5f5b7944afcf4afcc62fcb/18-sim-to-real.html):
  calibração e passagem de simulação para hardware.
- [Capítulo 19: QoS, diagnósticos e segurança em camadas](https://github.com/Pouya-Mansournia/ros2-zero-to-robot-fa/blob/d9d7c81e913d2252eb5f5b7944afcf4afcc62fcb/19-qos-dds-diagnostics-safety.html):
  compatibilidade publisher/subscriber, dados obsoletos, watchdogs e distinção
  entre supervisão ROS e proteção física.

#### Limites de aplicação

- ARCHO usa `diff_drive_controller` e duas rodas motrizes; não substituir nosso
  controlador Mecanum nem transportar sua geometria ou cinemática diferencial.
- O capítulo 8 mostra `enable_odom_tf: true` e o capítulo 9 habilita TF no EKF.
  Ao combinar os exemplos, é preciso desligar o TF do controlador; no DGBOT,
  manter uma única autoridade para `odom → base_footprint` e nossos remaps.
- Não copiar a máscara EKF: o exemplo habilita yaw e aceleração longitudinal
  da IMU. Seleção, gravidade, covariâncias e confiança no yaw das rodas devem
  seguir os sensores e testes locais, não o YAML didático.
- Os comandos manuais do capítulo 7 publicam diretamente no controlador.
  No DGBOT, testes devem passar pela entrada aprovada e por `dgbot_safety`,
  com timestamp e frame válidos; não contornar `cmd_vel/safe`.
- O capítulo 17 apresenta SocketCAN/CAN e EtherCAT como conceitos. Isso não
  substitui o CLP Delta nem define o mapa Modbus ou os objetos CiA 402 locais.
  O capítulo 19 não comprova conformidade NR-12 ou validação de parada física.
- A licença do livro é CC BY 4.0, não MIT: ao reutilizar material, preservar
  atribuição, link e indicação de alterações. A própria licença ressalva
  imagens e capturas de terceiros. Nesta revisão houve apenas estudo e links,
  sem copiar código, imagens ou traduzir capítulos para o repositório.

### Linorobot2

- [Repositório Linorobot2](https://github.com/linorobot/linorobot2)
- [Documentação do projeto](https://linorobot.github.io/linorobot2/)
- [Licença Apache-2.0](https://github.com/linorobot/linorobot2/blob/f6b0bd0350c4a9d6b815ef4bb5c701a1e5129711/LICENSE)

Estudado o branch `jazzy`, na revisão indicada na tabela. É uma referência
prioritária de comparação de integração por reunir Jazzy, descrição Mecanum,
Gazebo Sim, sensores, EKF, SLAM Toolbox e Nav2. Isso não significa que sua
configuração padrão seja um perfil holonômico pronto para o DGBOT.

#### Conteúdo útil e pontos de entrada

- [Modelo Mecanum](https://github.com/linorobot/linorobot2/blob/f6b0bd0350c4a9d6b815ef4bb5c701a1e5129711/linorobot2_description/urdf/robots/mecanum.urdf.xacro):
  composição de macros de chassi, rodas e sensores com propriedades físicas
  separadas. Comparar organização e relações geométricas, sem substituir o
  URDF preservado do DGBOT.
- [Roda Mecanum simplificada](https://github.com/linorobot/linorobot2/blob/f6b0bd0350c4a9d6b815ef4bb5c701a1e5129711/linorobot2_description/urdf/mech/mecanum_wheel.urdf.xacro):
  direções diagonais de atrito expressas em `base_footprint`. Seu contato usa
  cilindros e coeficientes diferentes do nosso modelo reduzido esférico;
  não transportar atrito, inércias ou dimensões sem validação física local.
- [EKF](https://github.com/linorobot/linorobot2/blob/f6b0bd0350c4a9d6b815ef4bb5c701a1e5129711/linorobot2_base/config/ekf.yaml):
  funde velocidades `vx`, `vy` e `vyaw` da odometria bruta com `vyaw` da IMU,
  sem habilitar yaw absoluto da IMU. Comparar a seleção de variáveis, não
  assumir que os mesmos pesos ou timeouts servem ao nosso AMR.
- [Launch Gazebo](https://github.com/linorobot/linorobot2/blob/f6b0bd0350c4a9d6b815ef4bb5c701a1e5129711/linorobot2_gazebo/launch/gazebo.launch.py):
  spawn via `ros_gz_sim`, bridges explícitos para relógio, odometria, IMU,
  LiDAR e câmera, e ativação do EKF com tempo simulado.
- [Sensores](https://github.com/linorobot/linorobot2/blob/f6b0bd0350c4a9d6b815ef4bb5c701a1e5129711/docs/sensors.md):
  configuração de extrínsecos, drivers e integração de câmeras de profundidade.
  Serve de comparação para RealSense; não aprova nossos frames/calibração nem
  substitui a integração específica de `sick_scan_xd`.

#### Divergências e cuidados

- O [controle Mecanum simulado](https://github.com/linorobot/linorobot2/blob/f6b0bd0350c4a9d6b815ef4bb5c701a1e5129711/linorobot2_description/urdf/controllers/omni_drive.urdf.xacro)
  usa o plugin nativo `gz::sim::systems::MecanumDrive`, não o controlador
  oficial `ros2_control`. No DGBOT, manter `mecanum_drive_controller` com
  `gz_ros2_control`; nunca carregar ambos sobre as mesmas juntas.
- Esse XACRO configura `MecanumDrive` e `OdometryPublisher` com o mesmo tópico
  `odom/unfiltered`. Não reproduzir essa composição: no DGBOT, odometria de
  rodas e ground truth ficam separadas, e apenas o EKF publica o TF local nos
  perfis integrados.
- Apesar de existir modelo Mecanum, o [YAML padrão do Nav2](https://github.com/linorobot/linorobot2/blob/f6b0bd0350c4a9d6b815ef4bb5c701a1e5129711/linorobot2_navigation/config/navigation.yaml)
  usa `DifferentialMotionModel`, Rotation Shim com Regulated Pure Pursuit e
  limites laterais nulos no velocity smoother. Preservar nosso `OmniMotionModel`,
  DWB holonômico e testes de deslocamento lateral; selecionar a base Mecanum
  no URDF não basta para tornar esse YAML holonômico.
- O [controlador físico documentado](https://github.com/linorobot/linorobot2/blob/f6b0bd0350c4a9d6b815ef4bb5c701a1e5129711/docs/base_controller.md)
  usa firmware micro-ROS, mantido em outro repositório, e o bringup inicia um
  agente serial ou UDP. Na revisão de 23/10 esse firmware não havia sido
  auditado; a leitura estática complementar de 26/10 está registrada abaixo.
  Ele não substitui nosso caminho NUC → Modbus TCP → CLP → CANopen/CiA 402.
- A interface de comando é `Twist` em `cmd_vel`. O
  [timeout de simulação em Python](https://github.com/linorobot/linorobot2/blob/f6b0bd0350c4a9d6b815ef4bb5c701a1e5129711/linorobot2_gazebo/linorobot2_gazebo/command_timeout.py)
  publica zero no mesmo tópico em que recebe comandos. Não adotar esse padrão
  de múltiplos publicadores na entrada final: manter `TwistStamped`, supervisão
  C++ e autoridade exclusiva de `dgbot_safety` em `cmd_vel/safe`.
- O YAML inclui Collision Monitor, mas isso não aprova proteção física ou
  NR-12. Tampouco transferir ganhos e limites de simulação para hardware sem
  calibração e aceite próprios.
- A [CI consultada](https://github.com/linorobot/linorobot2/blob/f6b0bd0350c4a9d6b815ef4bb5c701a1e5129711/.github/workflows/build.yml)
  constrói imagens de hardware/Gazebo com `ROBOT_BASE=2wd`; não é evidência de
  aceite de movimento lateral Mecanum ou do hardware industrial do DGBOT.
- Antes de reutilizar arquivos, conferir avisos Apache-2.0 e a origem/licença
  de dependências e assets. Nesta revisão foram adicionados apenas análise e
  links, sem importar código, instalar drivers ou executar scripts externos.

### Estudo direcionado à Sprint 13

Pesquisa complementar em **26/10/2026**, apenas documental e por leitura de
código selecionado. Não foram executados firmware, instaladores, exemplos de
motor ou conexões com equipamento. O resultado é o
[plano da Sprint 13](sprints.md#sprint-13--tração-real-controlada), não uma
aprovação de comandos físicos. Os manuais e o programa do hardware do AMR
continuam sendo entradas obrigatórias.

#### Linorobot2: watchdog local, feedback e limites da comparação

Consultado o repositório complementar `linorobot2_hardware`, revisão
[`1ed605af61a8`](https://github.com/linorobot/linorobot2_hardware/tree/1ed605af61a806f6bb593709da8bc8f9cec0cbdf):

- [`firmware/src/firmware.ino`](https://github.com/linorobot/linorobot2_hardware/blob/1ed605af61a806f6bb593709da8bc8f9cec0cbdf/firmware/src/firmware.ino):
  timeout de comando e parada na perda do agente, controle local e odometria
  baseada em RPM medido dos encoders. Aproveitar o princípio de reação local,
  não o transporte micro-ROS, os tempos ou a cinemática dentro do firmware.
  No DGBOT, a proposta é cinemática ROS e reação local CLP/drives.
- [`firmware/lib/kinematics/kinematics.cpp`](https://github.com/linorobot/linorobot2_hardware/blob/1ed605af61a806f6bb593709da8bc8f9cec0cbdf/firmware/lib/kinematics/kinematics.cpp):
  possui normalizações condicionais e limitação individual final de RPM;
  não fornece garantia geral de preservar a proporção de `vx`, `vy` e `wz`
  simultâneos. Não copiar sua política de saturação ou coeficiente geométrico.
- [`config/lino_base_config.h`](https://github.com/linorobot/linorobot2_hardware/blob/1ed605af61a806f6bb593709da8bc8f9cec0cbdf/config/lino_base_config.h):
  inversões de motor e encoder são distintas. Isso reforça testar identificação,
  sinal e escala separadamente, sem importar constantes de outro robô.
- [`calibration/src/firmware.ino`](https://github.com/linorobot/linorobot2_hardware/blob/1ed605af61a806f6bb593709da8bc8f9cec0cbdf/calibration/src/firmware.ino)
  e [`test_motors/src/firmware.cpp`](https://github.com/linorobot/linorobot2_hardware/blob/1ed605af61a806f6bb593709da8bc8f9cec0cbdf/test_motors/src/firmware.cpp):
  incluem acionamento em PWM máximo; a estimativa de resolução da calibração
  usa RPM configurado. **Não executar nem transportar esse procedimento ao
  AMR.** Calibrar contagens por volta por rotação física conhecida, sob
  procedimento próprio de baixa energia e supervisão.

#### Mecanumbot: contrato de comando não é backend industrial completo

Além dos arquivos já catalogados, lidos
[`hardware/stm32/main.c`](https://github.com/Trkkhrmn/ros2_amr_mecanumbot/blob/385b761c8c96757d2cade890c105f1dbfe187ed4/hardware/stm32/main.c)
e [`hardware/stm32/Core/protocol.c`](https://github.com/Trkkhrmn/ros2_amr_mecanumbot/blob/385b761c8c96757d2cade890c105f1dbfe187ed4/hardware/stm32/Core/protocol.c).
Há esboço de watchdog e parsing ASCII, mas a integração real do HAL e a
atualização do timestamp de recepção dependem de código externo. Isso não
comprova a cadeia completa de validade de comando, ACK e parada.

Aplicação no DGBOT: distinguir comando novo de tráfego/retransmissão; exigir
confirmação de aplicação pelo CLP, sessão e recuperação explícita. Não
interpretar porta conectada, sucesso de serviço ROS ou retorno de escrita
Modbus como confirmação de atuação física. Não importar seu firmware ou
protocolo UART para o caminho industrial.

#### Comissionamento e calibração

- [Zero to Robot, capítulo 18](https://github.com/Pouya-Mansournia/ros2-zero-to-robot-fa/blob/d9d7c81e913d2252eb5f5b7944afcf4afcc62fcb/18-sim-to-real.html):
  sequência alimentação/proteção → motores/encoders → backend → localização
  → navegação e testes progressivos. Adaptar ao CLP e à base Mecanum; não
  transportar procedimentos de alta energia nem adotar autostart como auto-arm.
- [Yahboom, calibração de velocidade/odometria](https://www.yahboom.net/study/ROSMASTER-X3/7266/):
  comparação de deslocamento e rotação com observação física e fatores de
  correção. Usar referência externa independente; TF/odometria não são prova
  da própria escala. Distâncias, ângulos e ganhos do curso não são limites
  iniciais aprovados para nosso AMR.
- `amr_nav_ws` permanece útil para integração didática, mas sua base
  diferencial e ausência de um backend industrial validado não sustentam
  decisões de tração Mecanum/CANopen nesta sprint.

#### Fontes oficiais e decisões ainda necessárias

O ros2_control fornece o mecanismo de plugin/lifecycle e opções de execução
assíncrona; o projeto ainda precisa medir seus próprios prazos de I/O e
testar o tratamento de falhas. Conferir os headers instalados do Jazzy antes
de escolher callbacks/exports, pois a documentação online também evolui.
`mecanum_drive_controller` continua responsável pela cinemática e odometria
das rodas; o backend fornece estados medidos e aplica comandos de juntas.

A CiA documenta que o perfil 402 tem funções e parâmetros opcionais, e que
a implementação varia entre fabricantes. Logo, não fixar modo de velocidade,
PDO ou sequência de habilitação sem identificar os quatro drives. A API
`modbus_write_registers` documenta uma operação FC16, não o ciclo de aplicação
do programa do CLP: atomicidade entre eixos e ACK precisam de contrato próprio.

Na consulta ao [manual oficial Delta AS, edição 2024-10-25](https://filecenter.deltaww.com/Products/download/06/060301/Manual/DELTA_IA-PLC_AS_HOM_EN_20241025.pdf),
o download redirecionou para verificação de termos; o PDF completo não foi
validado nesta pesquisa. Solicitar à automação cópia oficial aplicável à
variante instalada, projeto do CLP e manuais/EDS dos drives. Não inferir mapa,
módulos adicionais ou compatibilidade de comandos a partir de snippets de
busca ou de exemplos de outro modelo.

Foram registrados princípios e divergências, sem copiar código. Este estudo
não altera a API somente leitura da Sprint 12, não aprova mapa de escrita e
não certifica E-stop, STO ou atendimento à NR-12.

### Estudo direcionado à Sprint 14

Pesquisa em **28/10/2026**, cruzada com o código/documentação histórica do
commit local `faa4ae8` e a base atual `3a14b7f`. Somente leitura e planejamento:
nenhum driver externo executado, pacote instalado, câmera aberta ou rede de
sensor acessada. O resultado está no
[plano da Sprint 14](sprints.md#sprint-14--sensores-físicos).

#### Fontes primárias consultadas

| Fonte | Aplicação ao plano |
|---|---|
| [Wrapper oficial RealSense ROS 2](https://github.com/realsenseai/realsense-ros) | Instalação Jazzy/Ubuntu 24.04, seleção de unidade, QoS e composição dos streams; conferir release/SDK antes de implementar |
| [Launch oficial RealSense](https://github.com/realsenseai/realsense-ros/blob/ros2-master/realsense2_camera/launch/rs_launch.py) | Parâmetros disponíveis, espera/reconexão, TF, diagnóstico e processamento habilitado por perfil |
| [Implementação TF RealSense](https://github.com/realsenseai/realsense-ros/blob/ros2-master/realsense2_camera/src/tfs.cpp) | Extrínsecas do dispositivo e conversão de coordenadas: não duplicar seus frames com os do URDF |
| [IMU Calibration Tool, revisão 1.4](https://www.realsenseai.com/wp-content/uploads/2020/07/IMU_Calibration_Tool_for_Intel_RealSense-Depth_Cameras_Whitepaper.pdf) | A D455 contém acelerômetro/giroscópio; estudar calibração e limitações, não assumir que a unidade já está calibrada para o AMR |
| [Driver oficial SICK](https://github.com/SICKAG/sick_scan_xd) | Escolher apenas após identificar um modelo SICK suportado; não é um driver genérico para OLEI |
| [LaserScan Jazzy](https://github.com/ros2/common_interfaces/blob/jazzy/sensor_msgs/msg/LaserScan.msg) | Stamp do primeiro raio, sentido angular, `scan_time` e `time_increment` |
| [Imu Jazzy](https://github.com/ros2/common_interfaces/blob/jazzy/sensor_msgs/msg/Imu.msg) | Unidades, covariâncias desconhecidas e orientação ausente |
| [REP-117](https://github.com/ros-infrastructure/rep/blob/master/rep-0117.rst) | Distinguir leitura inválida, abaixo do mínimo e sem retorno; pacote perdido não é raio livre |
| [REP-118](https://github.com/ros-infrastructure/rep/blob/master/rep-0118.rst) | Encoding/unidade do depth e associação à calibração da imagem |
| [QoS Jazzy — fonte oficial](https://github.com/ros2/ros2_documentation/blob/jazzy/source/Concepts/Intermediate/About-Quality-of-Service-Settings.rst) | Compatibilidade publisher/subscriber e perfil sensor_data |
| [QoS de rosbag2 — fonte oficial Jazzy](https://github.com/ros2/ros2_documentation/blob/jazzy/source/How-To-Guides/Overriding-QoS-Policies-For-Recording-And-Playback.rst) | Captura/replay com políticas compatíveis, incluindo dados persistentes de TF |

O repositório oficial RealSense atualmente usa a organização `realsenseai`;
links antigos `IntelRealSense` redirecionam. As fontes `ros2-master` acima
foram lidas para pesquisa, **não fixadas como versão de runtime**. Registrar
release/commit, SDK e firmware escolhidos no gate 14A; não construir produção
a partir de branch flutuante por conveniência.

A documentação ROS em `docs.ros.org` recusou acesso automatizado nesta
consulta; foram usadas as fontes oficiais do branch Jazzy no GitHub, sem
contornar o bloqueio. Não foi identificado nesta pesquisa um driver oficial
OLEI LR-1BS5H com compatibilidade Jazzy demonstrada; isso não prova que não
exista. Obter manual/protocolo e indicação do fabricante antes da escolha.

#### Conclusões e limites

- O driver RealSense reúne accel/gyro com `unite_imu_method`; interpolação é
  candidata a ensaio, não estimador de yaw. Avaliar ruído, atraso e dependência
  comum USB com os streams de imagem; não selecionar IMU separada por omissão
  nem aprovar a integrada apenas por existir.
- TF e frames precisam de uma decisão por perfil: montagem do chassi e
  extrínsecas internas não são a mesma responsabilidade. A proposta é
  conservar os frames calibrados do driver, com revisão explícita da regra
  atual do URDF e sem aplicar a correção de nuvem específica do Gazebo.
- No legado local, o LiDAR calculava `time_increment` sobre o número de raios
  recortados e carimbava na publicação. Refazer essas partes e a reassembly
  sob contrato de aquisição/completude, sem tratar todos os inválidos como
  `+Inf`. Manual e captura autorizada continuam necessários.
- [Sensores do Linorobot2 / Jazzy](https://github.com/linorobot/linorobot2/blob/jazzy/docs/sensors.md)
  reforçam separar seleção de driver, montagem e dados consumidos por
  SLAM/Nav2. Não transportar seu instalador, parâmetros físicos ou escolha
  de LiDAR para o DGBOT. O branch consultado pode evoluir; a revisão anterior
  fixada no catálogo continua sendo referência histórica distinta.
- Yahboom, Zero to Robot e os exemplos AMR já catalogados continuam úteis
  para aprendizado de calibração/integração. Não demonstram protocolo OLEI,
  calibração D455, sincronização entre dispositivos ou segurança do nosso AMR.

Não houve cópia de código ou restauração de driver Python antigo. O estudo
não altera as APIs aprovadas de sensores: mudanças de TF, frame físico de
IMU, CameraInfo de depth e diagnóstico serão propostas em 14A antes do código.

### Estudo direcionado à Sprint 15

Pesquisa e planejamento em **28/10/2026**, sobre `1cc6f6b` (Sprint 14 offline).
Foram lidos configurações/launches e código selecionado de localização,
navegação, supervisão, safety e exportação de mapas do DGBOT; as pendências
físicas de 13/14 foram confrontadas com os contratos v0.8. Não foram
executados nós, testes de movimento, replay, drivers ou instaladores nesta
pesquisa. O resultado é o [plano da Sprint 15](sprints.md#sprint-15--localização-e-navegação-reais),
não um relatório de aceite ou nova autorização física.

Versões instaladas conferidas por `dpkg-query`: `robot_localization` 3.8.3,
Nav2/AMCL/controller 1.3.13, SLAM Toolbox 2.8.5 e
`mecanum_drive_controller` 4.42.1. Os links de código abaixo usam tags/revisão;
as páginas do site Jazzy podem receber backports e devem ser confrontadas com
essas versões durante a implementação.

| Fonte consultada | Aplicação / limite no DGBOT |
|---|---|
| [Configuração robot_localization 3.8.3](https://github.com/cra-ros-pkg/robot_localization/blob/3.8.3/doc/configuring_robot_localization.rst) | Seleção por variável/frame, modo planar e correlação da odometria. O exemplo não holonômico de `vy=0` não é restrição do Mecanum |
| [Preparação de dados 3.8.3](https://github.com/cra-ros-pkg/robot_localization/blob/3.8.3/doc/preparing_sensor_data.rst) | Frames de pose/twist, TF de montagem e convenções da IMU; não basta renomear header |
| [Parâmetros EKF 3.8.3](https://github.com/cra-ros-pkg/robot_localization/blob/3.8.3/params/ekf.yaml) | Predição sem correção pode continuar publicando; `use_control` modela resposta e não mede movimento |
| [AMCL Omni 1.3.13](https://github.com/ros-navigation/navigation2/blob/1.3.13/nav2_amcl/src/motion_model/omni_motion_model.cpp) | Ruído de translação/rotação/lateral; ajustar com medidas, sem copiar `alpha*` da simulação |
| [Gerador DWB 1.3.13](https://github.com/ros-navigation/navigation2/blob/1.3.13/nav2_dwb_controller/dwb_plugins/src/standard_traj_generator.cpp) | Amostragem e projeção de trajetória; preservar controle holonômico e validar custos/envelopes |
| [Tuning Guide Jazzy](https://docs.nav2.org/jazzy/configuration_and_development/tuning_guide/) | Footprint não circular, inflação e escolha de planner/controller; caminhos 2D não comprovam viabilidade orientada |
| [Smac Planner 1.3.13](https://github.com/ros-navigation/navigation2/blob/1.3.13/nav2_smac_planner/README.md) | Lattice admite modelos omni e footprint arbitrário; comparar com o NavFn existente em cenários representativos |
| [Configuração Lattice 1.3.13](https://github.com/ros-navigation/navigation2/blob/1.3.13/nav2_smac_planner/src/smac_planner_lattice.cpp) | `lattice_filepath` padrão aponta para primitivas Ackermann; escolher/validar conjunto omni explícito e resolução compatível |
| [Velocity Smoother Jazzy](https://docs.nav2.org/jazzy/configuration_and_development/configuration_guide/core_servers/configuring_velocity_smoother/) | CLOSED_LOOP depende de odometria rápida/pouco atrasada; revisar `TwistStamped`, timeout e restamping |
| [Implementação smoother 1.3.13](https://github.com/ros-navigation/navigation2/blob/1.3.13/nav2_velocity_smoother/src/velocity_smoother.cpp) | Conferir limites e tratamento do comando na versão instalada, não presumir API do rolling |
| [Collision Monitor 1.3.13](https://github.com/ros-navigation/navigation2/blob/1.3.13/nav2_collision_monitor/README.md) | Filtro adicional por fontes/zonas; não fornece certificação de proteção física |
| [Configuração Collision Monitor Jazzy](https://docs.nav2.org/jazzy/configuration_and_development/configuration_guide/core_servers/collision_monitor/configuring_collision_monitor_node/) | Expiração de fontes e polígonos por direção; timeout zero desabilita bloqueio e não será atalho para ensaio |
| [SLAM Toolbox 2.8.5](https://github.com/SteveMacenski/slam_toolbox/blob/2.8.5/README.md) | Diferenciar raster, grafo serializado, mapeamento e localização; uma autoridade global por perfil |
| [EKF Linorobot2 fixado](https://github.com/linorobot/linorobot2/blob/f6b0bd0350c4a9d6b815ef4bb5c701a1e5129711/linorobot2_base/config/ekf.yaml) e [Nav2 da mesma revisão](https://github.com/linorobot/linorobot2/blob/f6b0bd0350c4a9d6b815ef4bb5c701a1e5129711/linorobot2_navigation/config/navigation.yaml) | Integração didática; seu padrão diferencial/RPP e smoother sem lateral não são configuração omni pronta |

Conclusões de projeto, não resultados medidos:

- baseline físico inicial proposto: rodas `vx/vy` + giroscópio Z e controle
  preditivo desabilitado até identificação; pesos/limites dependem dos ensaios;
- manter DWB como candidato de controle e estudar Lattice omni para a base
  não circular; benchmark e envelope medido precedem a escolha física;
- AMCL com mapa congelado é a primeira proposta de localização global;
  SLAM concorrente e pose inicial fictícia ficam proibidos;
- preservar os guards sim-only existentes; entradas físicas precisam de
  política/contratos próprios e do supervisor físico ainda pendente;
- morte do cliente de missão não pode depender só de cancelamento de action:
  planejar lease/inibição supervisionada e confirmação independente de parada;
- referências didáticas Yahboom, AMR e Zero to Robot continuam no catálogo
  anterior; não foram reexecutadas nem usados seus parâmetros físicos.

Nenhum código upstream foi copiado. O estudo não muda os contratos v0.8,
os parâmetros de simulação, os atalhos Make ou a condição bloqueada do físico.
Algumas URLs antigas sem prefixo de versão do site Nav2 retornaram 404;
foram usadas as páginas Jazzy atuais e fontes com tag, sem inferir conteúdo
das páginas indisponíveis.

### Aplicação às próximas implementações

Na execução offline parcial da Sprint 15 em **03/11/2026**, as APIs de
`rclcpp_action` foram conferidas nos headers Jazzy instalados e na
[fonte oficial Jazzy](https://github.com/ros2/rclcpp/blob/jazzy/rclcpp_action/include/rclcpp_action/client.hpp).
O probe compara os plugins NavFn/Smac Lattice 1.3.13 instalados, usando seu
conjunto omni explícito e registrando a metadata/hash das primitivas, sem
copiar algoritmos ou primitivas para o repositório. Resultado e restrições:
[autonomia offline](validation/autonomy.md). Não altera a escolha do planner
físico, não instala firmware/SDK e não aprova os gates de hardware.

Na execução parcial de 14B em 28/10/2026, foram conferidas novamente as fontes
Jazzy de [LaserScan](https://github.com/ros2/common_interfaces/blob/jazzy/sensor_msgs/msg/LaserScan.msg),
[Imu](https://github.com/ros2/common_interfaces/blob/jazzy/sensor_msgs/msg/Imu.msg),
[Image](https://github.com/ros2/common_interfaces/blob/jazzy/sensor_msgs/msg/Image.msg),
[CameraInfo](https://github.com/ros2/common_interfaces/blob/jazzy/sensor_msgs/msg/CameraInfo.msg),
REP-117/118 e a
[CLI oficial de replay](https://github.com/ros2/rosbag2/blob/jazzy/ros2bag/ros2bag/verb/play.py).
A implementação própria usa essas semânticas e as APIs Jazzy instaladas;
não houve cópia de driver ou protocolo externo. As fontes de mensagem/replay
não aprovam firmware, calibração, protocolo UDP OLEI ou limites físicos.

As referências complementam, sem alterar, os [contratos locais](contracts.md):

1. manter C++ para nós de produção e Python para launches;
2. manter `cmd_vel/safe` como única entrada externa do controlador, sem
   bridges paralelos de velocidade que contornem `dgbot_safety`;
3. comparar sinais e unidades em testes de frente/trás, lateral e rotação,
   respeitando juntas, eixos e geometria do nosso URDF;
4. manter EKF como autoridade de `odom → base_footprint` nos perfis integrados,
   e apenas SLAM **ou** AMCL como autoridade de `map → odom`;
5. preservar o caminho industrial documentado em
   [comunicação industrial](architecture/industrial.md): NUC → Modbus TCP →
   Delta AS228T → CANopen/CiA 402 → drives. UART/STM32 e CAN genérico dos
   exemplos não aprovam mapas, comandos ou limites do AMR físico;
6. manter a Sprint 12 somente leitura até validação física e autorização
   apropriadas; exemplos externos não aprovam acionamento nem segurança NR-12.

## Automatic Addison

- [Índice de tutoriais](https://automaticaddison.com/tutorials/)
- [URDF de robô móvel no ROS 2 Jazzy](https://automaticaddison.com/create-and-visualize-a-mobile-robot-with-urdf-ros-2-jazzy/)
- [Simulação Mecanum no ROS 2 Jazzy](https://automaticaddison.com/how-to-simulate-a-mobile-robot-in-gazebo-ros-2-jazzy/)
- [URDF versus SDF](https://automaticaddison.com/urdf-vs-sdf-link-pose-joint-pose-visual-collision/)

### Conteúdo útil

- construção incremental de URDF/XACRO;
- convenções de eixos e frames;
- inércia, visual e colisão;
- cinemática direta e inversa Mecanum;
- fluxo didático de simulação e controle.

### Restrições

- verificar a data e a distribuição usada por cada artigo;
- exemplos antigos podem usar Gazebo Classic, Foxy ou Galactic;
- exemplos didáticos não definem parâmetros do AMR físico;
- APIs e nomes devem ser conferidos na documentação oficial do Jazzy.
- a implementação própria de controlador Mecanum apresentada no tutorial não
  será copiada: o Jazzy atual já fornece o controlador oficial usado pelo DGBOT.

## Como usar uma referência em implementação

Ao incorporar uma ideia externa:

1. registrar URL, data de consulta e versão/distribuição da fonte;
2. identificar se houve cópia, adaptação ou apenas estudo conceitual;
3. verificar licença antes de copiar código ou arquivos;
4. comparar mensagens, tópicos, frames e parâmetros com `contracts.md`;
5. validar a API no Jazzy/Harmonic instalado;
6. criar teste local e documentar divergências relevantes.

Snippets copiados, quando legalmente permitidos, devem preservar atribuição e
aviso de licença exigidos pela fonte. Ausência de licença significa que o
código não deve ser incorporado ao repositório.
