# Nav2 Jazzy — `bt_navigator` e `docking_server`

## Contexto

Ao retomar o Nav2 em ROS 2 Jazzy, o bringup de navegacao ficava incompleto:

```text
controller_server: inactive [2]
planner_server: inactive [2]
behavior_server: inactive [2]
collision_monitor: inactive [2]
bt_navigator: Node not found ou nao ativo
```

O lifecycle manager abortava antes de ativar todos os nos.

Arquivo principal afetado:

```text
src/dgbot_navigation/config/sim/nav2_params.yaml
```

## Problema 1 — `bt_navigator`

### Sintoma

O `bt_navigator` falhava ao criar o navigator `navigate_to_pose`.

Erro observado anteriormente:

```text
Failed to create navigator id navigate_to_pose.
Exception: ID [ComputePathToPose] already registered
```

### Causa Raiz

O bloco `bt_navigator` ainda tinha uma lista manual de `plugin_lib_names` com
plugins BT internos do Nav2:

```yaml
plugin_lib_names:
  - nav2_compute_path_to_pose_action_bt_node
  - nav2_compute_path_through_poses_action_bt_node
  - ...
```

No Nav2 Jazzy, os plugins BT internos ja sao carregados automaticamente. A lista
manual deve ser usada apenas para plugins customizados adicionais. Ao listar
plugins internos novamente, o `ComputePathToPose` era registrado duas vezes.

### Correcao Aplicada

A lista `plugin_lib_names` foi removida.

O bloco foi alinhado ao padrao do Jazzy:

```yaml
bt_navigator:
  ros__parameters:
    use_sim_time: True
    global_frame: map
    robot_base_frame: base_footprint
    odom_topic: /odom
    bt_loop_duration: 10
    default_server_timeout: 20
    wait_for_service_timeout: 1000
    action_server_result_timeout: 900.0
    navigators: ["navigate_to_pose", "navigate_through_poses"]
    navigate_to_pose:
      plugin: "nav2_bt_navigator::NavigateToPoseNavigator"
    navigate_through_poses:
      plugin: "nav2_bt_navigator::NavigateThroughPosesNavigator"
    error_code_names:
      - compute_path_error_code
      - follow_path_error_code
```

### Evidencia de Resolucao

Depois da correcao, os logs passaram a mostrar:

```text
[bt_navigator]: Creating navigator id navigate_to_pose of type nav2_bt_navigator::NavigateToPoseNavigator
[bt_navigator]: Creating navigator id navigate_through_poses of type nav2_bt_navigator::NavigateThroughPosesNavigator
```

Ou seja, o `bt_navigator` deixou de ser o bloqueador.

## Problema 2 — `docking_server`

### Sintoma

Depois que o `bt_navigator` configurou corretamente, o lifecycle avancou ate o
`docking_server` e abortou:

```text
[docking_server]: Charging dock plugins not given!
[docking_server]: An error occurred while getting the dock plugins!
[lifecycle_manager_navigation]: Failed to change state for node: docking_server
[lifecycle_manager_navigation]: Failed to bring up all requested nodes. Aborting bringup.
```

### Causa Raiz

No ROS 2 Jazzy, o `nav2_bringup/launch/navigation_launch.py` inclui
`docking_server` na lista de lifecycle nodes e tambem lanca o executavel
`opennav_docking`.

O `nav2_params.yaml` do DGBOT nao tinha bloco `docking_server`, entao o servidor
de docking subia sem `dock_plugins`.

### Correcao Aplicada

Foi adicionado um bloco `docking_server` com o plugin padrao:

```yaml
docking_server:
  ros__parameters:
    use_sim_time: True
    controller_frequency: 50.0
    initial_perception_timeout: 5.0
    wait_charge_timeout: 5.0
    dock_approach_timeout: 30.0
    undock_linear_tolerance: 0.05
    undock_angular_tolerance: 0.1
    max_retries: 3
    base_frame: "base_footprint"
    fixed_frame: "odom"
    dock_backwards: false
    dock_prestaging_tolerance: 0.5

    dock_plugins: ["simple_charging_dock"]
    simple_charging_dock:
      plugin: "opennav_docking::SimpleChargingDock"
      docking_threshold: 0.05
      staging_x_offset: -0.7
      use_external_detection_pose: true
      use_battery_status: false
      use_stall_detection: false
```

O frame foi adaptado para o DGBOT:

```yaml
base_frame: "base_footprint"
fixed_frame: "odom"
```

## Resultado

Apos as duas correcoes:

- `bt_navigator` configura corretamente;
- `docking_server` configura corretamente;
- o lifecycle manager consegue ativar a pilha Nav2;
- os nos chegam a `active [3]`.

## Comandos de Validacao

Build do pacote de navegacao:

```bash
colcon build --symlink-install --packages-select dgbot_navigation
```

Como funciona:

- `colcon build`: compila/instala pacotes ROS 2.
- `--symlink-install`: usa links simbolicos para facilitar desenvolvimento.
- `--packages-select dgbot_navigation`: compila apenas o pacote de navegacao.

Executar simulacao:

```bash
source install/setup.bash
ros2 launch dgbot_bringup sim.launch.py
```

Conferir lifecycle:

```bash
ros2 lifecycle get /bt_navigator
ros2 lifecycle get /controller_server
ros2 lifecycle get /planner_server
ros2 lifecycle get /behavior_server
ros2 lifecycle get /collision_monitor
ros2 lifecycle get /docking_server
```

Resultado esperado:

```text
active [3]
```

## Referencias Usadas

### Arquivos locais instalados pelo ROS 2 Jazzy

Comparativo usado no NUC:

```text
/opt/ros/jazzy/share/nav2_bringup/params/nav2_params.yaml
/opt/ros/jazzy/share/nav2_bringup/launch/navigation_launch.py
```

O primeiro contem os blocos de exemplo de `bt_navigator` e `docking_server`.
O segundo mostra que o Jazzy inclui `docking_server` na lista de lifecycle nodes
e lanca o pacote `opennav_docking`.

### Documentacao oficial

- Nav2 Configuration Guide:
  <https://docs.nav2.org/configuration/index.html>
- Behavior-Tree Navigator:
  <https://docs.nav2.org/configuration/packages/configuring-bt-navigator.html>
- Docking Server:
  <https://docs.nav2.org/configuration/packages/configuring-docking-server.html>
- Nav2 Jazzy API — Docking Framework:
  <https://api.nav2.org/nav2-jazzy/html/md_nav2_docking_README.html>

Observacao importante da documentacao do `bt_navigator`: no Jazzy, as
bibliotecas BT internas do Nav2 sao incluidas automaticamente; `plugin_lib_names`
deve ser usado para plugins customizados.
