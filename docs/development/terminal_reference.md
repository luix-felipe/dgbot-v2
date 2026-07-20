# Referência de Terminal: Linux e ROS 2

Esta é uma folha de consulta para desenvolvimento, teste e diagnóstico do
DGBOT. Execute os comandos a partir de `/home/luixf/dgbot-v2`, salvo indicação
contrária.

## Convenções de Segurança

| Marca | Uso |
| --- | --- |
| Seguro | Leitura, build, teste ou inspeção sem acionar hardware |
| SIM | Publica comandos ou movimenta apenas o robô simulado |
| HW | Requer sensor ou interface física conectada |
| SUDO | Modifica o host ou captura tráfego de rede |

Não use comandos de velocidade com o AMR apoiado no chão. O workspace ainda
não possui arbitragem de comando, E-stop e backend industrial integrados. Não
há comandos de escrita Modbus documentados porque o driver e o mapa de
registradores ainda não foram implementados e validados.

## Ambiente e Workspace — Seguro

```bash
cd /home/luixf/dgbot-v2
source /opt/ros/jazzy/setup.bash
source install/setup.bash

./tools/ws.bash doctor
./tools/ws.bash list
./tools/ws.bash build
./tools/ws.bash test
./tools/ws.bash docs
./tools/ws.bash diagram
```

Contexto do Git e do overlay:

```bash
git status --short --branch
git diff --stat
git diff --check
ros2 pkg prefix dgbot_bringup
ros2 pkg executables dgbot_sensors
```

Descobrir arquivos instalados de um pacote:

```bash
ros2 pkg prefix --share dgbot_navigation
find install/dgbot_navigation/share/dgbot_navigation -maxdepth 3 -type f
```

## Launches e Processos

Mostrar argumentos sem executar:

```bash
ros2 launch dgbot_bringup sim.launch.py --show-args
ros2 launch dgbot_bringup real_sensors.launch.py --show-args
```

Executar simulação:

```bash
export ROS_DOMAIN_ID=42
export ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST
ros2 launch dgbot_bringup sim.launch.py
```

Use o mesmo `ROS_DOMAIN_ID` em todos os terminais desse ensaio. O isolamento
local reduz o risco de descobrir outro grafo ROS 2 na rede; ele não substitui a
desconexão de qualquer backend físico.

Mais saída do sistema de launch:

```bash
ros2 launch --debug dgbot_bringup sim.launch.py
ros2 launch --show-all-subprocesses-output dgbot_bringup sim.launch.py
```

Ver processos relacionados:

```bash
pgrep -af 'ros2|gz|rviz|nav2|slam|robot_state_publisher'
```

Use `Ctrl+C` no terminal que iniciou o launch. Se algo permanecer ativo,
identifique o PID antes de usar `kill`; não encerre processos por nome às
cegas.

Separar Gazebo de bridge ROS durante uma falha de sensor:

```bash
gz topic -l | sort | rg -i 'scan|odom|imu|camera|cmd_vel'
gz topic -i -t /scan
gz topic -e -t /scan -n 1
```

## Grafo ROS 2 — Seguro

```bash
ros2 node list
ros2 node info /ekf_filter_node
ros2 topic list -t
ros2 service list -t
ros2 action list -t
ros2 param list
```

Detalhar conexões e QoS de um tópico:

```bash
ros2 topic info --verbose /scan
ros2 topic info --verbose /cmd_vel
```

Medir ou ler dados:

```bash
ros2 topic echo /scan --once --timeout 5
ros2 topic echo /odom --field twist.twist --once --timeout 5
ros2 topic hz /scan
ros2 topic bw /camera/camera/depth/color/points
ros2 topic delay --use-sim-time /scan  # perfil sim
ros2 topic delay /scan                 # perfil real
```

Se `echo` não receber um sensor em `best_effort`, teste explicitamente o perfil
de QoS:

```bash
ros2 topic echo /scan --once --qos-profile sensor_data
```

## Parâmetros, Lifecycle e Nav2 — Seguro

```bash
ros2 param list /controller_server
ros2 param get /controller_server use_sim_time
ros2 param dump /controller_server

ros2 lifecycle nodes
ros2 lifecycle get /controller_server
ros2 lifecycle list /controller_server

ros2 action list -t
ros2 action info /navigate_to_pose
```

Uma falha do Nav2 deve ser lida junto com `/tf`, `/scan`, `/odom`, `/map` e o
estado lifecycle. Reiniciar o stack sem verificar essas entradas costuma
apenas apagar a evidência da causa.

## TF e Tempo — Seguro

Transformações essenciais:

```bash
ros2 run tf2_ros tf2_echo map base_footprint
ros2 run tf2_ros tf2_echo odom base_footprint
ros2 run tf2_ros tf2_echo base_footprint laser_frame
ros2 topic hz /tf
ros2 topic echo /clock --once --timeout 5
```

Gerar o relatório completo de frames:

```bash
mkdir -p artifacts/tf
cd artifacts/tf
ros2 run tf2_tools view_frames
cd ../..
```

Compare o PDF gerado com a cadeia esperada `map -> odom -> base_footprint ->
base_link -> sensores`. Mais de uma autoridade para a mesma transformação é um
erro arquitetural, mesmo quando o RViz parece funcionar.

## Rosbag e Reprodução — SIM/Condicional

Registrar um baseline de navegação em simulação:

```bash
mkdir -p artifacts/bags
ros2 bag record --use-sim-time -o artifacts/bags/sim_baseline \
  --topics /clock /scan /odom /odometry/filtered /imu/data \
  /tf /tf_static /cmd_vel /map
```

Sensores de imagem geram bags grandes; adicione-os apenas quando forem parte da
hipótese investigada.

```bash
ros2 bag info artifacts/bags/sim_baseline
```

O bag acima contém `/cmd_vel`. Sua reprodução só pode ocorrer em outro
terminal/domínio isolado, sem backend físico:

```bash
export ROS_DOMAIN_ID=42
export ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST
ros2 bag play artifacts/bags/sim_baseline --clock
```

Nunca reproduza um bag com comando no domínio do AMR real. Para diagnóstico de
sensores, prefira gravar sem `/cmd_vel`. Use nomes com perfil e objetivo, como
`real_sensors_packet_loss`, e registre o commit associado. `artifacts/` não é
versionado.

## SLAM e Mapas — SIM ou Bancada

Verificar produção e metadados do mapa:

```bash
ros2 topic hz /map
ros2 topic echo /map_metadata --once --timeout 5
ros2 service list -t | rg 'slam|map'
```

Salvar um mapa candidato fora dos arquivos oficiais:

```bash
mkdir -p artifacts/maps
ros2 run nav2_map_server map_saver_cli \
  -f artifacts/maps/factory_floor_candidate
```

O par YAML/PGM só deve ir para um diretório versionado depois da validação de
escala, fechamento de loop, artefatos e frame de origem.

## Movimento Mecanum — Bloqueado Até Haver Perfil Isolado

O executável pode ser localizado sem iniciá-lo:

```bash
ros2 pkg executables dgbot_bringup | rg mecanum_motion_validator
```

O `mecanum_motion_validator` publica em `/cmd_vel`. O único `sim.launch.py`
atual também inicia Nav2/collision monitor, então executar o validador junto
desse perfil cria produtores concorrentes. Antes de repetir o ensaio, deve ser
criado um perfil `base-only` ou um argumento de launch que desative Nav2 e
qualquer outro produtor de velocidade.

Mesmo depois desse isolamento, o validador deve ser usado somente em simulação:
ele ainda não aplica tolerâncias automáticas nem termina com sucesso/falha de
teste. Consulte o [procedimento e suas limitações](../validation/mecanum_motion_validator_2026-07-09.md).

## LiDAR OLEI — HW

Executar somente o driver, depois de confirmar rede e parâmetros:

```bash
ros2 launch dgbot_sensors olei_lr_1bs5h.launch.py --show-args
ros2 launch dgbot_sensors olei_lr_1bs5h.launch.py
```

Inspecionar interfaces e rota:

```bash
ip -brief address
ip route
ss -lunp | rg ':2368'
```

Confirmar pacotes UDP na interface atualmente documentada — HW + SUDO:

```bash
sudo tcpdump -ni enp87s0 udp port 2368 -c 20
```

Depois do launch:

```bash
ros2 node info /olei_lr_1bs5h_driver
ros2 topic hz /scan
ros2 topic echo /scan --field header --once --timeout 5
```

`enp87s0` é o nome registrado na bancada atual; descubra a interface correta
com `ip -brief address` em outra máquina.

## RealSense D455 — HW

```bash
lsusb | rg -i 'Intel|RealSense'
rs-enumerate-devices
ros2 launch dgbot_sensors realsense_d455.launch.py
ros2 topic list -t | rg 'camera|depth|color|points'
ros2 topic hz /camera/camera/color/image_raw
ros2 topic hz /camera/camera/depth/image_rect_raw
ros2 topic hz /camera/camera/depth/color/points
```

`rs-enumerate-devices` só existe quando as ferramentas do librealsense estão
instaladas. Queda de frequência ou ausência da point cloud pode indicar porta
USB 2, carga excessiva ou configuração do driver.

Bringup conjunto da bancada, ainda sem tração:

```bash
ros2 launch dgbot_bringup real_sensors.launch.py --show-args
ros2 launch dgbot_bringup real_sensors.launch.py
```

## Recursos do Host — Seguro

```bash
top
free -h
df -h
ps -eo pid,stat,pcpu,pmem,comm --sort=-pcpu | head
dmesg --level=err,warn | tail -n 50
```

`dmesg` pode exigir permissão adicional conforme a configuração do host. Para
Gazebo, RViz e point clouds, observe CPU, memória e GPU antes de concluir que a
frequência baixa vem do driver.

## Descoberta DDS — Seguro

```bash
printenv | rg '^(ROS_DOMAIN_ID|RMW_IMPLEMENTATION|ROS_LOCALHOST_ONLY|ROS_AUTOMATIC_DISCOVERY_RANGE)='
ros2 daemon status
ros2 daemon stop
ros2 daemon start
```

Só reinicie o daemon após registrar o grafo observado. Entre máquinas,
confirme mesmo `ROS_DOMAIN_ID`, rede multicast permitida e clocks de sistema
coerentes.

## Instalação de Dependências — SUDO

Inspecionar antes de instalar:

```bash
rosdep check --from-paths src --ignore-src --rosdistro jazzy
rosdep install --from-paths src --ignore-src --rosdistro jazzy -r --simulate
```

Instalar no host:

```bash
sudo apt install python3-rosdep
sudo rosdep init
rosdep update
rosdep install --from-paths src --ignore-src --rosdistro jazzy -r -y
```

`sudo rosdep init` é executado uma única vez por host. Revise a lista de
pacotes antes da instalação quando estiver em uma máquina de produção.

Para um relatório amplo do ambiente ROS:

```bash
ros2 doctor --report
```
