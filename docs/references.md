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
| [Guia oficial de configuração do robot_localization](https://github.com/cra-ros-pkg/robot_localization/blob/rolling-devel/doc/configuring_robot_localization.rst) | Evitar duplicar pose/velocidade dos encoders e selecionar variáveis no frame correto |

Antes de usar uma interface, conferir a documentação da versão instalada. Um
nome comum como `cmd_vel` pode ser apenas convenção, enquanto uma interface
como `<controller_name>/reference` pertence à API específica do controlador.

## Yahboom ROSMASTER X3

- [Portal de estudo ROSMASTER X3](https://www.yahboom.net/study/ROSMASTER-X3)
- [Repositório ROSMASTERX3](https://github.com/YahboomTechnology/ROSMASTERX3)

### Conteúdo útil

- cinemática de rodas Mecanum;
- controle de motores, leitura de encoders e PID;
- CAN, IMU, LiDAR e câmera de profundidade;
- organização de URDF, TF, launch, SLAM e navegação;
- exemplos de integração em um robô omnidirecional completo.

### Restrições

- o curso ROS 2 declara instalação do Humble, não Jazzy;
- o repositório também referencia Foxy e hardware Yahboom específico;
- drivers, firmware, tópicos e frames pertencem ao ROSMASTER X3;
- o repositório público não apresenta arquivo `LICENSE` na raiz na verificação
  de 4 de agosto de 2026.

Por isso, usar a Yahboom para entendimento, comparação arquitetural e casos de
teste. Não copiar código para o DGBOT sem identificar licença e origem. Quando
uma ideia for reimplementada, registrar o link consultado e escrever testes
contra os contratos locais.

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
