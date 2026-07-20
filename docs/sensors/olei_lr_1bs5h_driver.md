# OLEI LR-1BS5H — Driver ROS 2

## Objetivo

Integrar o LiDAR real OLEI LR-1BS5H ao ROS 2 publicando `sensor_msgs/LaserScan`.

Fluxo atual:

```text
LiDAR real -> UDP 2368 -> dgbot_sensors -> /scan
```

## Evidencias de Comunicacao

O LiDAR foi detectado na interface Ethernet `enp87s0`.
Esta é uma evidência de bancada histórica; descubra a interface do host atual e
repita a captura antes de concluir que a rede continua igual.

Captura bruta:

```bash
sudo tcpdump -ni enp87s0 udp port 2368 -c 20
```

Como funciona:

- `sudo`: executa com permissao de administrador.
- `tcpdump`: captura pacotes de rede.
- `-n`: evita resolução de nomes durante o diagnóstico.
- `-i enp87s0`: escolhe a interface Ethernet registrada naquele teste.
- `udp port 2368`: filtra apenas pacotes UDP na porta 2368.
- `-c 20`: encerra depois de 20 pacotes.

Resultado esperado:

```text
192.168.1.100.49153 > dgbot-NUC11TNHi7.2368: UDP, length 1240
```

## Protocolo Usado

Manual OLEI LR-1BS:

- pacote UDP: 1240 bytes;
- header: 40 bytes;
- dados: 150 blocos de 8 bytes;
- cada bloco contem angulo, distancia, intensidade e campo reservado;
- identificador do pacote: `0xFEF0010F`;
- formato: little-endian.

Campos principais:

```text
offset 0: identificador 0xFEF0010F
offset 4: versao de protocolo
offset 6: distance ratio
offset 10: modelo
offset 28: timestamp em ms
offset 32: rotacao
```

## Conversao Para LaserScan

O sensor envia uma volta completa de 360 graus:

```text
360 / 0.225 = 1600 pontos
```

O campo util do LR-1BS5H e 270 graus:

```text
270 / 0.225 = 1200 intervalos
```

Incluindo os extremos:

```text
1201 amostras
```

Convencao adotada:

```text
bruto 45°   -> ROS -135°
bruto 180°  -> ROS 0°    frente do robo
bruto 315°  -> ROS +135°
```

Assim, o LiDAR real fica alinhado ao LiDAR simulado:

```text
angle_min = -2.356194 rad
angle_max =  2.356194 rad
angle_increment = 0.003926991 rad
range_min = 0.2 m
range_max = 25.0 m
```

## Pacote ROS 2

Pacote criado:

```text
src/dgbot_sensors
```

Arquivos principais:

```text
src/dgbot_sensors/
  package.xml
  setup.py
  config/real/olei_lr_1bs5h.yaml
  launch/olei_lr_1bs5h.launch.py
  dgbot_sensors/olei_lr_1bs5h_driver.py
```

Executavel:

```text
olei_lr_1bs5h_driver
```

## Rodar o Driver

Compilar:

```bash
colcon build --symlink-install --packages-select dgbot_sensors
```

Esse é um build incremental. Em uma instalação nova, faça primeiro
`./tools/ws.bash build` para compilar todas as dependências locais.

Como funciona:

- `colcon build`: compila/instala pacotes ROS 2.
- `--symlink-install`: usa links simbolicos no `install/`, facilitando alteracoes.
- `--packages-select dgbot_sensors`: compila apenas o pacote de sensores.

Carregar o ambiente:

```bash
source /opt/ros/jazzy/setup.bash
source install/setup.bash
```

Como funciona:

- `source`: executa o script no terminal atual.
- `install/setup.bash`: configura variaveis para o ROS encontrar os pacotes do workspace.

Rodar via launch:

```bash
ros2 launch dgbot_sensors olei_lr_1bs5h.launch.py
```

Como funciona:

- `ros2 launch`: inicia um ou mais nos ROS definidos em um launch file.
- `dgbot_sensors`: pacote onde esta o launch.
- `olei_lr_1bs5h.launch.py`: arquivo de launch.

Rodar diretamente:

```bash
ros2 run dgbot_sensors olei_lr_1bs5h_driver
```

Como funciona:

- `ros2 run`: executa um unico no/executavel.
- `dgbot_sensors`: pacote.
- `olei_lr_1bs5h_driver`: executavel registrado no `setup.py`.

## Validacao

Listar topicos:

```bash
ros2 topic list -t | rg 'scan'
```

Como funciona:

- `ros2 topic list -t`: lista topicos ROS e seus tipos.
- `|`: envia a saida do comando anterior para o proximo.
- `rg 'scan'`: filtra linhas que contem `scan`.

Ler uma mensagem:

```bash
ros2 topic echo /scan --once
```

Como funciona:

- `ros2 topic echo`: imprime mensagens de um topico.
- `/scan`: topico do LiDAR real.
- `--once`: imprime uma mensagem e encerra.

Medir frequencia:

```bash
ros2 topic hz /scan
```

Resultado esperado com o rotor do LiDAR em 600 RPM:

```text
average rate: 10.0
```

## Estado Atual

Validado em teste temporario:

- pacotes UDP chegam ao NUC;
- identificador `0xFEF0010F` confirmado;
- modelo reportado: `LR-1BS5`;
- distancia em `1 mm/count`;
- 1600 pontos brutos por volta;
- 1201 amostras no LaserScan filtrado;
- publicacao temporaria em `/olei/scan` validada a 10 Hz.

Driver oficial do workspace criado para publicar `/scan` no modo real.

Validado tambem via bringup real:

```bash
ros2 launch dgbot_bringup real_sensors.launch.py
```

Esse launch sobe `robot_state_publisher`, driver OLEI e RViz sem iniciar
Gazebo ou `ros_gz_bridge`.
