# LiDAR Travado em Range Minimo com Gazebo Harmonic

Em um URDF, cada link tem três geometrias separadas:
`<visual>` — o que você vê no Gazebo e RViz. Não interage com a física.

`<collision>` — o que o motor de física e os sensores detectam. Geralmente uma versão simplificada do visual.

`<inertial>` — massa e momento de inércia.

A regra de ouro: visual pode ser detalhado, collision deve ser simples.

## Diagnostico do LiDAR travado em range_min

Data: 2026-05-25

Contexto:
O LiDAR do DGBOT publicava `/scan`, mas os ranges apareciam travados em
`range_min = 0.05`, ou o topico `/scan` aparecia no Gazebo sem publisher real.
Isso impedia o SLAM de criar o frame `map` e fazia o RViz mostrar erro como
`Frame [map] does not exist`.

Sintoma principal:

```bash
ros2 topic echo /scan --once
```

Resultado observado:

```text
range_min: 0.05000000074505806
ranges:
- 0.05000000074505806
- 0.05000000074505806
- ...
```

## Hipoteses verificadas

1. Frame fixo do RViz em `map`.

Conclusao: nao era a causa raiz. O frame `map` nao aparecia porque o SLAM nao
recebia um scan valido. Para depuracao inicial, usar `odom`, `base_footprint`
ou `laser_frame` como Fixed Frame no RViz.

2. TF do LiDAR.

Comando:

```bash
ros2 run tf2_ros tf2_echo base_footprint laser_frame
```

Conclusao: a transformacao existe e e fixa, como esperado para uma junta fixa.
Ela nao deve mudar quando o robo anda.

Comando correto para verificar movimento do robo:

```bash
ros2 run tf2_ros tf2_echo odom base_footprint
```

Esse comando confirmou que a odometria e o movimento estavam vivos.

3. Bridge ROS/Gazebo.

Comandos:

```bash
gz topic -l | sort | grep -Ei 'scan|lidar|laser'
gz topic -i -t /scan
gz topic -e -t /scan -n 1
```

Resultado critico:

```text
/scan
No publishers on topic [/scan]
Subscribers:
  ... gz.msgs.LaserScan
```

Conclusao: o problema estava antes da bridge. O topico `/scan` existia porque
o `ros_gz_bridge` estava inscrito nele, mas o sensor do Gazebo nao estava
publicando.

4. Posicao fisica do LiDAR.

A posicao inicial era:

```xml
<origin xyz="0.276 0 0.350" rpy="0 0 0"/>
```

Essa pose colocava o LiDAR dentro do volume visual/collision do AMR. A collision
simplificada do `base_link` tambem ocupava a regiao do sensor. Portanto, mesmo
com o sensor publicando corretamente, essa pose era geometricamente ruim e
poderia causar auto-leitura em `range_min`.

5. Collision do proprio LiDAR.

O `laser_frame` tinha uma collision cilindrica no mesmo frame onde o sensor
nascia. Para evitar auto-intersecao, a collision do LiDAR foi removida. O corpo
visual/inercial foi mantido, deslocado levemente em relacao ao plano do feixe.

6. Render engine do Gazebo.

O mundo usava:

```xml
<render_engine>ogre</render_engine>
```

Com `gpu_lidar`, isso nao criava publisher real em `/scan` no Gazebo. A correcao
que resolveu foi usar:

```xml
<render_engine>ogre2</render_engine>
```

Arquivo:

```text
src/dgbot_description/worlds/dgbot_world.sdf
```

## Alteracoes finais aplicadas

Arquivo:

```text
src/dgbot_description/urdf/lidar.xacro
```

Alteracoes:

- LiDAR movido para fora do volume do chassi:

```xml
<origin xyz="0.276 0 0.720" rpy="${pi} 0 0"/>
```

- `roll=pi` mantido.
- Sensor mantido como `gpu_lidar`.
- Collision do `laser_frame` removida.
- Visual/inertial do corpo do LiDAR deslocados para `z=0.050` no frame do sensor.

Arquivo:

```text
src/dgbot_description/worlds/dgbot_world.sdf
```

Alteracao:

```xml
<render_engine>ogre2</render_engine>
```

## Comandos de validacao

Confirmar publisher no Gazebo:

```bash
gz topic -i -t /scan
```

Deve existir publisher em `/scan`.

Ler scan bruto no Gazebo:

```bash
gz topic -e -t /scan -n 1
```

Ler scan no ROS 2:

```bash
ros2 topic echo /scan --once
```

Verificar movimento do robo:

```bash
ros2 run tf2_ros tf2_echo odom base_footprint
```

Verificar transform fixa do LiDAR:

```bash
ros2 run tf2_ros tf2_echo base_footprint laser_frame
```

## Conclusao

A causa final do bloqueio de publicacao foi o uso de `gpu_lidar` com
`render_engine=ogre`. Em Gazebo Harmonic/Gz Sim 8 neste ambiente, o LiDAR passou
a funcionar quando o mundo usou `ogre2`.

A posicao original do LiDAR tambem era inadequada, pois ficava dentro do volume
do AMR. Portanto, mesmo com `ogre2`, voltar para a pose original nao e
recomendado.
