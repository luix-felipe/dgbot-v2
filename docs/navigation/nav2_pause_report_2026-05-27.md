# Relatorio de Pausa — Nav2 Pos-Reorganizacao

> **Relato histórico encerrado.** A correção Jazzy descrita neste arquivo foi
> validada posteriormente. Referências a "bloqueador atual" registram o momento
> da investigação; a branch de refatoração ainda precisa ser revalidada em um
> host com as dependências completas. Consulte o [status vivo](../status.md).

Data: 2026-05-27

## Objetivo

Registrar tudo que foi feito na pilha Nav2 apos a reorganizacao do workspace e
marcar exatamente onde paramos, para permitir pausa temporaria enquanto o foco
muda para:

- troca do modelo do LiDAR;
- inicio da integracao da camera e do LiDAR com o AMR real.

## Contexto

Apos a reorganizacao do workspace, o ponto de entrada principal passou a ser:

```text
src/dgbot_bringup/launch/sim.launch.py
```

O arquivo principal de parametros de navegacao em simulacao ficou em:

```text
src/dgbot_navigation/config/sim/nav2_params.yaml
```

O objetivo desta etapa era destravar o bringup do Nav2 em ROS 2 Jazzy.

## Correcoes Ja Feitas

### Plugins do controller server

Erro anterior:

```text
nav2_pure_pursuit_controller::PurePursuitController does not exist
```

Correcao aplicada:

```yaml
primary_controller: "nav2_regulated_pure_pursuit_controller::RegulatedPurePursuitController"
```

Evidencia em log:

```text
Created internal controller for rotation shimming:
FollowPath of type nav2_regulated_pure_pursuit_controller::RegulatedPurePursuitController
```

Conclusao: o `controller_server` passou a configurar corretamente.

### Plugin do planner server

Erro anterior:

```text
nav2_navfn_planner/NavfnPlanner does not exist
```

Correcao aplicada:

```yaml
plugin: "nav2_navfn_planner::NavfnPlanner"
```

Evidencia em log:

```text
Created global planner plugin GridBased of type nav2_navfn_planner::NavfnPlanner
```

Conclusao: o `planner_server` passou a configurar corretamente.

### Modelo de movimento do AMCL

Configuracao anterior:

```yaml
robot_model_type: "nav2_amcl::MecanumMultiHypothesisFilter"
```

Configuracao atual:

```yaml
robot_model_type: "nav2_amcl::OmniMotionModel"
```

Motivo: o Nav2 instalado em Jazzy exporta `DifferentialMotionModel` e
`OmniMotionModel`; para o DGBOT Mecanum, o modelo omni e o mais coerente entre
os disponiveis.

### Threshold lateral do Mecanum

Configuracao anterior:

```yaml
min_y_velocity_threshold: 0.5
```

Configuracao atual:

```yaml
min_y_velocity_threshold: 0.001
```

Motivo: `0.5 m/s` e alto demais e pode fazer o Nav2 ignorar movimentos
laterais pequenos.

### Progress checker

Configuracao anterior:

```yaml
progress_checker_plugin: "progress_checker"
```

Configuracao atual:

```yaml
progress_checker_plugins: ["progress_checker"]
```

Motivo: no Nav2 Jazzy, o padrao e lista de plugins.

### Behavior plugins

Configuracao anterior usava nomes com barra:

```yaml
plugin: "nav2_behaviors/Spin"
```

Configuracao atual usa pluginlib com `::`:

```yaml
plugin: "nav2_behaviors::Spin"
```

O mesmo ajuste foi aplicado para:

- `BackUp`
- `Wait`
- `DriveOnHeading`
- `AssistedTeleop`

## Collision Monitor

Problema encontrado:

```text
parameter 'observation_sources' is not initialized
```

Diagnostico:

O `collision_monitor` era lancado pelo Nav2, mas nao tinha bloco de parametros
no `nav2_params.yaml`.

Solucao incorporada ao arquivo:

```yaml
collision_monitor:
  ros__parameters:
    use_sim_time: True
    base_frame_id: "base_footprint"
    odom_frame_id: "odom"
    cmd_vel_in_topic: "cmd_vel_smoothed"
    cmd_vel_out_topic: "cmd_vel"
    state_topic: "collision_monitor_state"
    transform_tolerance: 0.2
    source_timeout: 1.0
    base_shift_correction: True
    stop_pub_timeout: 2.0
    polygons: ["FootprintApproach"]
    FootprintApproach:
      type: "polygon"
      action_type: "approach"
      footprint_topic: "/local_costmap/published_footprint"
      time_before_collision: 1.2
      simulation_time_step: 0.1
      min_points: 6
      visualize: False
      enabled: True
    observation_sources: ["scan"]
    scan:
      type: "scan"
      topic: "/scan"
      min_height: 0.15
      max_height: 2.0
      enabled: True
```

Evidencia em log:

```text
[collision_monitor]: [scan]: Creating Scan
[collision_monitor]: [FootprintApproach]: Creating Polygon
```

Conclusao: o erro de `observation_sources` foi resolvido.

## Estado Atual do Nav2

Atualizacao em 2026-06-09: este bloqueador foi resolvido. Ver tambem:

```text
docs/troubleshooting/nav2_jazzy_bt_docking.md
```

O texto abaixo fica como historico do diagnostico.

O lifecycle manager avancou ate o `bt_navigator`.

Sequencia observada:

```text
Configuring controller_server
Configuring smoother_server
Configuring planner_server
Configuring route_server
Configuring behavior_server
Configuring velocity_smoother
Configuring collision_monitor
Configuring bt_navigator
```

O bloqueador atual e:

```text
[FATAL] [bt_navigator]:
Failed to create navigator id navigate_to_pose.
Exception: ID [ComputePathToPose] already registered
```

## Hipotese Principal

O bloco `bt_navigator` do `nav2_params.yaml` ainda lista manualmente varios
plugins em:

```yaml
plugin_lib_names:
  - nav2_compute_path_to_pose_action_bt_node
  - nav2_compute_path_through_poses_action_bt_node
  - ...
```

No Nav2 Jazzy, os plugins BT internos ja sao carregados automaticamente. A lista
manual provavelmente registra `ComputePathToPose` uma segunda vez, causando:

```text
ID [ComputePathToPose] already registered
```

## Proxima Acao ao Retomar Nav2

Resolvida em 2026-06-09.

1. Comparar o bloco `bt_navigator` oficial do Jazzy com o do DGBOT.
2. Remover a lista manual `plugin_lib_names` ou substitui-la por lista vazia.
3. Adicionar, se necessario, os nomes de erro recomendados pelo Jazzy:

```yaml
error_code_names:
  - compute_path_error_code
  - follow_path_error_code
```

## Resolucao Aplicada em 2026-06-09

O bloco `bt_navigator` foi alinhado ao padrao do Nav2 Jazzy:

- remocao de `plugin_lib_names`;
- adicao de `navigators`;
- adicao de `NavigateToPoseNavigator`;
- adicao de `NavigateThroughPosesNavigator`;
- adicao de `error_code_names`.

Depois disso, o `bt_navigator` configurou corretamente, mas o lifecycle avancou
ate outro bloqueador:

```text
[docking_server]: Charging dock plugins not given!
```

Foi adicionado o bloco `docking_server` com
`opennav_docking::SimpleChargingDock`, conforme o exemplo oficial do Jazzy em:

```text
/opt/ros/jazzy/share/nav2_bringup/params/nav2_params.yaml
```

Resultado final: os nos Nav2 chegaram a `active [3]`.

4. Validar YAML.
5. Rebuild do pacote `dgbot_navigation`.
6. Rodar novamente `ros2 launch dgbot_bringup sim.launch.py`.
7. Verificar se todos os lifecycle nodes passam para `active`.

## Comandos Uteis Para Retomada

### Comparar bloco oficial do `bt_navigator`

```bash
sed -n '/^bt_navigator:/,/^controller_server:/p' /opt/ros/jazzy/share/nav2_bringup/params/nav2_params.yaml
```

Como funciona:

- `sed`: ferramenta de leitura/edicao de texto por linha.
- `-n`: nao imprime o arquivo inteiro automaticamente.
- `/^bt_navigator:/`: encontra uma linha que comeca com `bt_navigator:`.
- `^`: significa inicio da linha.
- `,/^controller_server:/`: vai ate a linha que comeca com `controller_server:`.
- `p`: imprime o intervalo encontrado.

### Ver o bloco atual do DGBOT

```bash
sed -n '/^bt_navigator:/,/^controller_server:/p' src/dgbot_navigation/config/sim/nav2_params.yaml
```

Mesmo comando anterior, mas aplicado ao arquivo do DGBOT.

### Procurar erro nos logs recentes

```bash
grep -RInE "bt_navigator|collision_monitor|lifecycle_manager|FATAL|ERROR|exception|Failed to" ~/.ros/log
```

Como funciona:

- `grep`: procura texto em arquivos.
- `-R`: busca recursiva em subpastas.
- `-I`: ignora arquivos binarios.
- `-n`: mostra numero da linha.
- `-E`: permite expressao regular com alternativas separadas por `|`.
- `"A|B|C"`: procura qualquer um dos termos.
- `~/.ros/log`: pasta padrao de logs do ROS 2.

### Validar YAML

```bash
python3 -c 'import yaml; yaml.safe_load(open("src/dgbot_navigation/config/sim/nav2_params.yaml")); print("OK")'
```

Como funciona:

- `python3 -c`: executa um trecho curto de Python no terminal.
- `import yaml`: carrega o parser YAML.
- `yaml.safe_load(...)`: tenta ler o arquivo como YAML valido.
- Se houver erro de indentacao ou sintaxe, o comando mostra excecao.

### Reinstalar o pacote de navegacao

```bash
colcon build --symlink-install --packages-select dgbot_navigation
```

Como funciona:

- `colcon build`: compila/instala pacotes ROS 2 do workspace.
- `--symlink-install`: cria links simbolicos no `install/`, facilitando testes
  sem copiar tudo novamente.
- `--packages-select dgbot_navigation`: limita o build ao pacote de navegacao.

## Pausa Planejada

Antes de continuar o Nav2, o foco muda para sensores reais:

- atualizar documentacao e descricao conforme novo modelo do LiDAR;
- levantar interface fisica e driver do LiDAR real;
- levantar interface fisica e driver da camera real;
- definir topicos reais esperados;
- definir frames reais e calibracao TF;
- separar o que entra em `real` e o que entra em `hybrid`.

## Estado de Retomada

Quando voltarmos ao Nav2, retomar diretamente do gargalo:

```text
bt_navigator: ID [ComputePathToPose] already registered
```

Nao e necessario reabrir os problemas antigos de:

- plugin do controller;
- plugin do planner;
- `collision_monitor` sem `observation_sources`;
- LiDAR travado em `range_min`.

Esses pontos ja foram superados nesta etapa.
