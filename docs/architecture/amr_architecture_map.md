# Mapa da Arquitetura do AMR

Este mapa e a visao-mae da arquitetura do DGBOT. Ele foi extraido dos fontes,
launches, configuracoes e documentos existentes no repositorio em 2026-07-18.

Arquivos renderizados:

- [SVG vetorial](amr_architecture_overview.svg): imagem principal, indicada para
  ampliar e navegar pelos rotulos.
- [PNG em alta resolução](amr_architecture_overview.png): pré-visualização raster.
- [Fonte Graphviz DOT](amr_architecture_overview.dot): diagrama editável.

![Visão macro da arquitetura do AMR](amr_architecture_overview.svg)

## Convencao de Estado

| Aparencia | Significado |
| --- | --- |
| Verde, linha solida | Implementado e ligado por pelo menos um launch atual |
| Amarelo, linha solida | Codigo ou configuracao existe, mas a integracao e parcial |
| Cinza, linha tracejada | Planejado, placeholder ou protocolo ainda sem codigo |
| Vermelho | Risco ou ambiguidade arquitetural que precisa de decisao |

O mapa representa o estado do repositorio, nao uma captura ao vivo do grafo
ROS 2. Um bloco verde significa que existe uma composicao implementada e
documentada; a validacao em uma maquina especifica ainda depende das
dependencias ROS e do hardware conectado.

Nesta maquina, as dependencias externas de runtime `nav2_bringup`,
`slam_toolbox`, `robot_localization`, `ros_gz_*` e `realsense2_camera` nao
estavam disponiveis para levantar um grafo ao vivo. Os fluxos verdes de
simulacao combinam codigo atual com evidencias de execucao registradas no
repositorio; os sensores reais combinam codigo atual com validacoes de bancada
documentadas.

## Leitura em Camadas

1. `dgbot_bringup` escolhe e monta o perfil de execucao.
2. `dgbot_description` define corpo, juntas, sensores e frames do robo.
3. Sensores simulados ou reais publicam no mesmo contrato ROS 2 sempre que
   possivel, principalmente `/scan`, `/imu/data` e topicos de camera.
4. `dgbot_localization` combina odometria, IMU, LiDAR e TF para produzir mapa e
   pose.
5. `dgbot_navigation` transforma uma missao em trajetoria e comando de
   velocidade.
6. A cadeia de safety deve arbitrar o comando antes de qualquer atuador real.
7. Na arquitetura fisica alvo, o NUC conversa com o CLP por Modbus TCP; o CLP
   conversa com os quatro drives por CANopen/CiA 402.

## Pacotes do Workspace

| Pacote | Papel | Estado resumido |
| --- | --- | --- |
| `dgbot_bringup` | Orquestracao dos perfis | `sim` e sensores reais existem; `real` completo e `hybrid` nao |
| `dgbot_description` | URDF/Xacro, meshes, frames, sensores Gazebo | Ativo em sim e bancada real |
| `dgbot_sensors` | Drivers e launches dos sensores reais | OLEI e RealSense validados em bancada |
| `dgbot_localization` | EKF e SLAM Toolbox | Perfil sim implementado; perfil real pendente |
| `dgbot_navigation` | Nav2, planner, controller, costmaps e behaviors | Perfil sim configurado |
| `dgbot_hardware` | `ros2_control` e futura interface industrial | Mock existe; Modbus real nao existe |
| `dgbot_safety` | Watchdog e parada segura | Prototipo existe, fora do bringup atual |
| `dgbot_interfaces` | Mensagens, servicos e actions proprios | Estrutura vazia |

## Contratos de Comunicacao Principais

| Contrato | Origem atual | Consumidores principais | Transporte/protocolo |
| --- | --- | --- | --- |
| `/scan` | LiDAR Gazebo ou driver OLEI | SLAM, costmaps, collision monitor, RViz | ROS 2/DDS; OLEI chega antes por UDP 2368 |
| `/imu/data` | IMU Gazebo | EKF | ROS 2/DDS via `ros_gz_bridge` |
| `/odom` | `MecanumDrive` do Gazebo | EKF, Nav2, validador | ROS 2/DDS via `ros_gz_bridge` |
| `/odometry/filtered` | EKF | Ainda nao ligado ao Nav2 atual | ROS 2/DDS |
| `/map` | SLAM Toolbox | Nav2 e RViz | ROS 2/DDS |
| `/tf`, `/tf_static` | RSP, Gazebo, EKF e SLAM | Todo o sistema espacial | ROS 2/DDS |
| `/cmd_vel` | Nav2/collision monitor, validador ou watchdog | Gazebo; futura cadeia de hardware | ROS 2/DDS; precisa de arbitragem |
| Camera | Gazebo RGBD ou RealSense | RViz e futura percepcao | ROS 2/DDS; D455 chega antes por USB 3 |
| `/emergency_stop` | Watchdog prototipo | Consumidor final ainda nao integrado | ROS 2/DDS |
| Registradores do CLP | Futuro driver Modbus | CLP Delta AS228T | Ethernet/Modbus TCP, planejado |
| Estado/comando dos drives | CLP Delta AS228T | Quatro drives | CANopen/CiA 402, planejado |

## Pontos Que o Mapa Expõe

- `/cmd_vel` possui varios produtores e ainda nao tem um arbitro central seguro.
- O watchdog atual assina e publica no mesmo `/cmd_vel`, criando risco de
  realimentacao; os documentos do projeto ja registram essa pendencia.
- Gazebo e EKF podem publicar a mesma transformacao `odom -> base_footprint`.
- Nav2 usa `/odom` no arquivo atual, enquanto o EKF publica
  `/odometry/filtered`; a escolha da odometria de navegacao precisa ser
  consolidada.
- O `dgbot_hardware` contem mock `ros2_control`, mas o fluxo principal de
  simulacao usa diretamente o plugin `MecanumDrive` do Gazebo.
- O bloco de AMCL esta parametrizado no YAML do Nav2, mas nao e iniciado no
  fluxo atual de SLAM em modo `mapping`.
- A TF da RealSense pode ser publicada tanto pelo URDF quanto pelo driver; a
  autoridade final depende da montagem e calibracao fisica.
- A geometria do Xacro e o parametro cinematico do controller Mecanum nao
  resultam hoje no mesmo semissoma; isso deve ser medido e consolidado antes da
  tracao real.
- Modbus TCP, CLP, CANopen/CiA 402, drives, encoders e E-stop fisico estao no
  desenho alvo, mas ainda nao possuem uma cadeia executavel no workspace.

## Regenerar as Imagens

Na raiz do workspace:

```bash
./tools/ws.bash diagram
```

Comandos Graphviz equivalentes:

```bash
dot -Tsvg docs/architecture/amr_architecture_overview.dot \
  -o docs/architecture/amr_architecture_overview.svg
dot -Tpng -Gdpi=180 docs/architecture/amr_architecture_overview.dot \
  -o docs/architecture/amr_architecture_overview.png
```
