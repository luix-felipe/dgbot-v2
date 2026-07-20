# Arquitetura de Execucao do DGBOT

Para uma leitura visual de pacotes, nos, topicos e protocolos, consulte o
[mapa macro da arquitetura do AMR](amr_architecture_map.md).
Para nomes, produtores, consumidores e decisões abertas, consulte os
[contratos de interfaces](interface_contracts.md).

Este documento organiza os perfis de execucao do DGBOT para separar simulacao,
robo real e cenarios hibridos de teste.

## Objetivo

Separar claramente tres modos de operacao:

- `sim`: ambiente totalmente simulado.
- `real`: robo fisico com drivers reais.
- `hybrid`: combinacoes controladas entre sensores reais e fisica/sistema simulado.

A meta e evitar que configuracoes de simulação, hardware real e testes hibridos
fiquem misturadas nos mesmos arquivos sem intencao clara.

## Matriz de Modos

| Item | sim | real | hybrid |
| --- | --- | --- | --- |
| Objetivo | Desenvolvimento, validacao em Gazebo e testes sem hardware fisico | Operacao no AMR fisico | Testes intermediarios com parte real e parte simulada |
| Gazebo Harmonic | Sim | Nao | Parcial |
| `ros_gz` | Sim | Nao | Parcial |
| Fisica simulada | Sim | Nao | Sim, quando necessario |
| Mundo SDF | Sim | Nao | Sim, quando houver fisica simulada |
| `use_sim_time` | `true` | `false` | Depende da fonte principal de tempo |
| Atuadores | Simulados | Reais | Simulados ou reais, conforme teste |
| Hardware interface | Fake/mock ou plugin de simulacao | Drivers reais | Misto |
| Modbus | Nao | Sim, se usado no hardware fisico | Possivel |
| CANopen | Nao | Sim, se usado no hardware fisico | Possivel |
| Sensores simulados | Sim | Nao | Possivel |
| Sensores reais | Nao | Sim | Sim |
| LiDAR | Gazebo `/scan` | LiDAR fisico `/scan` | Preferencialmente real, se o teste for percepcao |
| Camera | Gazebo RGBD | Camera fisica | Real ou simulada |
| IMU | Gazebo IMU | IMU fisica | Real ou simulada |
| Odometry | Gazebo/plugin/controlador simulado | Encoders/controlador real | Depende do teste |
| EKF | Sim, com `use_sim_time` | Sim, com tempo real | Sim, coerente com as fontes usadas |
| SLAM | Sim | Sim, se mapeando no robo real | Sim, se houver scan real ou simulado valido |
| Nav2 | Sim | Sim | Sim |
| Safety | Basico para sim | Obrigatorio e rigoroso | Obrigatorio quando houver atuador real |
| E-stop fisico | Nao | Sim | Sim, se qualquer atuador real estiver ativo |

## Estrutura Alvo do Workspace

Estrutura conceitual recomendada:

```text
src/
  dgbot_description/
    urdf/
    meshes/
    rviz/
    worlds/

  dgbot_bringup/
    launch/
      sim.launch.py
      real.launch.py
      hybrid.launch.py
    config/
      sim/
      real/
      hybrid/

  dgbot_localization/
    config/
      sim/
      real/
      hybrid/
    maps/

  dgbot_navigation/
    config/
      sim/
      real/
      hybrid/
    behavior_trees/
    waypoints/

  dgbot_hardware/
    src/
    include/
    config/

  dgbot_sensors/
    launch/
    config/
      sim/
      real/
      hybrid/

  dgbot_safety/
  dgbot_interfaces/
```

## Responsabilidades por Pacote

### `dgbot_description`

Responsavel por descrever o robo:

- URDF/XACRO.
- Meshes.
- Sensores montados no robo.
- Frames.
- Worlds de Gazebo quando forem especificos do robo/projeto.
- Configuracoes RViz relacionadas a visualizacao do modelo.

Nao deve ser o orquestrador principal do sistema.

### `dgbot_bringup`

Responsavel por iniciar o sistema:

- `sim.launch.py`
- `real.launch.py`
- `hybrid.launch.py`
- composicao de description, controle, sensores, localizacao, navegacao e safety.

Este pacote deve ser o ponto de entrada principal para operar o DGBOT.

### `dgbot_hardware`

Responsavel por interfaces de hardware:

- fake/mock hardware para desenvolvimento.
- integracao Modbus.
- integracao CANopen.
- interfaces `ros2_control`.

### `dgbot_sensors`

Responsavel por drivers e launches de sensores:

- LiDAR real.
- Camera real.
- parametros por modo de execucao.
- publicacao de topicos como `/scan`, `/camera/*` e equivalentes hibridos.

### `dgbot_localization`

Responsavel por:

- EKF.
- SLAM Toolbox.
- mapas.
- parametros por modo de execucao.

### `dgbot_navigation`

Responsavel por:

- Nav2.
- behavior trees.
- waypoints.
- parametros por modo de execucao.

### `dgbot_safety`

Responsavel por:

- watchdogs.
- E-stop logico.
- interfaces de seguranca.
- regras de bloqueio de comandos.

No modo `real`, safety deve ser tratado como obrigatorio.

## Regras de Separacao

1. Arquivos de simulacao nao devem ser usados implicitamente no modo real.
2. `use_sim_time: true` deve ficar restrito aos modos que usam clock de simulacao.
3. Drivers reais nao devem ser carregados no modo `sim`.
4. Fake/mock hardware nao deve ser carregado no modo `real`.
5. Qualquer modo que acione atuadores reais deve carregar safety.
6. `hybrid` deve declarar explicitamente quais topicos sao reais e quais sao simulados.
7. A description deve ser parametrizavel sempre que possivel, para evitar URDFs divergentes.

## Topicos Esperados por Modo

### `sim`

Fontes principais:

- `/clock`: Gazebo.
- `/scan`: Gazebo LiDAR via `ros_gz_bridge`.
- `/odom`: Gazebo/plugin/controlador simulado.
- `/imu/data`: Gazebo IMU.
- `/camera/*`: Gazebo RGBD.
- `/cmd_vel`: ROS 2 para Gazebo via bridge.

### `real`

Fontes principais:

- `/scan`: LiDAR fisico.
- `/odom`: controlador/encoders reais.
- `/imu/data`: IMU fisica.
- `/camera/*`: camera fisica, se presente.
- `/cmd_vel`: Nav2/safety para controlador real.
- `/emergency_stop`: safety.

### `hybrid`

Deve ser definido por cenario. Exemplos:

- Sensores reais + robo simulado.
- LiDAR real + Nav2/SLAM + Gazebo apenas para visualizacao.
- Atuadores simulados + IMU real.

Cada cenario hibrido deve documentar:

- fonte de `/clock`;
- fonte de `/scan`;
- fonte de `/odom`;
- fonte de `/tf`;
- se existe qualquer atuador real ativo;
- safety obrigatorio ou nao.

## Estado Atual

Hoje o fluxo funcional principal esta em:

```text
src/dgbot_bringup/launch/sim.launch.py
```

Este launch executa o modo `sim` e orquestra description, Gazebo Harmonic,
`ros_gz`, EKF, SLAM Toolbox, Nav2 e RViz.

## Organizacao Aplicada

Em 2026-05-26, o workspace foi reorganizado para aproximar a estrutura real da
matriz `sim` / `real` / `hybrid`:

- `src/dgbot_bringup/launch/sim.launch.py`: ponto de entrada principal do modo `sim`.
- `src/dgbot_bringup/config/sim/controllers.yaml`: configuração preservada
  fora do `sim.launch.py` atual para avaliação posterior.
- `src/dgbot_bringup/config/real/ros2_control.yaml`: configuracao reservada para o perfil real.
- `src/dgbot_hardware/config/hardware_params.yaml`: parametros fisicos/de hardware usados pelo XACRO.
- `src/dgbot_localization/config/sim/ekf.yaml`: EKF do modo simulado.
- `src/dgbot_localization/config/sim/slam_params.yaml`: SLAM Toolbox do modo simulado.
- `src/dgbot_navigation/config/sim/nav2_params.yaml`: Nav2 do modo simulado.
- `src/dgbot_navigation/launch/navigation.launch.py`: composicao generica do Nav2;
  exige que `use_sim_time` e `params_file` sejam informados pelo perfil chamador,
  para nao selecionar configuracao de simulacao implicitamente.
- `docs/validation/`: arquivos de validacao, como snapshots de TF.
- Launch e Xacro legados quebrados foram removidos do workspace ativo; o
  histórico permanece recuperável pelo Git.

O pacote `dgbot_description` ficou responsavel por URDF/XACRO, meshes, worlds e
RViz. Ele nao deve voltar a ser o orquestrador principal do sistema.

## Proximos Passos

1. Revalidar na branch atual as correções Jazzy do Nav2 já comprovadas
   historicamente, depois de resolver as dependências deste host.
2. Separar fontes de comando, arbitragem, safety e backend; criar também um
   perfil de simulação sem Nav2 para ensaios Mecanum isolados.
3. Consolidar uma autoridade de `odom -> base_footprint` e a fonte de
   odometria consumida pelo Nav2.
4. Medir geometria Mecanum e revisar covariâncias/IMU antes de qualquer uso em
   hardware real.
5. Criar `real.launch.py` apenas quando drivers, safety e critérios de bancada
   estiverem definidos.
6. Criar `hybrid.launch.py` por cenário, evitando um híbrido genérico demais.
7. Documentar a origem dos tópicos reais de LiDAR, IMU, câmera, odometria e
   safety.

A ordem completa e os critérios de saída estão no [roadmap vivo](../roadmap.md).
