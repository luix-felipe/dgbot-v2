# dgbot_description

Descrição cinemática e visual do DGBOT-V2.

## Conteúdo

- `urdf/dgbot.urdf.xacro`: modelo principal;
- `urdf/model/`: camada mecânica modular do DGBOT;
- `urdf/imu.xacro` e `urdf/camera.xacro`: frames adicionais dos sensores;
- `urdf/model/lidar.xacro`: geometria e frame do LiDAR;
- `meshes/model/`: malhas CAD rastreadas em milímetros;
- `rviz/description.rviz`: inspeção do modelo e da árvore TF;
- `worlds/minimal_world.sdf`: baseline validado da simulação sem sensores ou
  controle;
- `worlds/factory_floor.sdf`: cenário industrial reutilizado pelo perfil
  integrado de `dgbot_sensors`;
- `launch/view_model.launch.py`: inspeção sem Gazebo ou atuadores;
- `launch/simulation.launch.py`: spawn determinístico no Gazebo Harmonic.

O modelo base não contém plugins, sensores simulados nem `ros2_control`. Essas
integrações pertencem às sprints de simulação e controle.

O modelo derivado do CAD em `urdf/model/` constitui a camada mecânica de
`urdf/dgbot.urdf.xacro`. Após a validação integrada de 18 de agosto de 2026,
o modelo anterior, as malhas antigas e a exportação bruta foram removidos para
que exista uma única descrição canônica no workspace.

Como as rodas exportadas pelo CAD são cilindros facetados sem roletes, o
modelo constrói seu visual Mecanum por Xacro: cubo, flanges e nove cápsulas
inclinadas por roda. Essa camada é somente visual. No modelo neutro a colisão
é cilíndrica; com `mecanum_contact:=true`, o Gazebo usa esfera de raio
`0,0475 m` e atrito direcional no frame do chassi, seguindo o exemplo oficial
do Gazebo Sim 8. Isso representa a liberdade lateral dos roletes sem
colisões retas que alteram o raio efetivo nem juntas passivas adicionais.

Os quatro motorredutores em `motors.xacro` ficam fixos ao chassi e se estendem
da face interna das rodas em direção ao centro. `top_cover.xacro` fecha a
abertura superior do quadro com uma tampa removível e quatro fixadores. Como o
CAD não fornece essas duas peças, suas dimensões são provisórias e ficam
centralizadas em `properties.xacro`.

As propriedades de massa do CAD foram rejeitadas por erro de material
na exportação. Enquanto o AMR não é pesado, a dinâmica usa o baseline manual
histórico: `45,2 kg` no chassi, `0,4 kg` em cada roda e `0,45 kg` no LiDAR.
Uma estimativa separada de `3,0 kg` representa a eletrônica embarcada. A camada
mecânica sem carga soma `50,25 kg`; o modelo oficial completo acrescenta os
`0,072 kg` da câmera e totaliza `50,322 kg`. As inércias correspondentes são
recalculadas pelas colisões primitivas.

Uma carga útil opcional pode ser acrescentada com o argumento
`payload_mass`, em quilogramas. Nesse caso, a massa dinâmica total é
`50,322 kg + payload_mass`. A caixa de carga é uma representação provisória,
centralizada sobre a tampa; ela não define a capacidade mecânica do AMR.

O LiDAR separa a carcaça `lidar_mount_link` do frame de dados `laser_frame`.
No modelo promovido, ambos mantêm eixos canônicos para `LaserScan`; a pose
continua provisória até a medição física. A câmera possui frames de cor e
profundidade, incluindo seus frames ópticos.
O pacote exporta também a raiz de recursos para o Gazebo resolver as malhas
referenciadas por `package://dgbot_description/...`.

## Inspeção

```bash
source /opt/ros/jazzy/setup.bash
colcon build --symlink-install --packages-select dgbot_description
source install/setup.bash
ros2 launch dgbot_description view_model.launch.py
```

Uma carga útil pode ser passada pelo argumento Xacro:

```bash
ros2 launch dgbot_description view_model.launch.py \
  xacro_args:="payload_mass:=20.0"
```

Na simulação completa da fábrica, o argumento é direto:

```bash
ros2 launch dgbot_sensors factory_sim.launch.py payload_mass:=20.0
```

O ensaio automatizado sem interface gráfica usa:

```bash
ros2 launch dgbot_description simulation.launch.py \
  xacro_args:="payload_mass:=20.0" headless:=true gui:=false
```

Para executar sem RViz e sem GUI:

```bash
ros2 launch dgbot_description view_model.launch.py \
  launch_rviz:=false use_joint_state_publisher_gui:=false
```

## Simulação mínima

Com interface gráfica:

```bash
ros2 launch dgbot_description simulation.launch.py
```

Somente servidor, como usado no ensaio de estabilidade:

```bash
ros2 launch dgbot_description simulation.launch.py headless:=true gui:=false
```

`headless:=true` ativa EGL (`--headless-rendering`) além do modo servidor.
`gui:=false` sem headless preserva o renderizador padrão. Os perfis de
sensores ainda precisam de renderização; diagnóstico de GPU/WSL em
`docs/validation/bringup.md`, na raiz do repositório.

O launch aceita `paused`, `x`, `y`, `z`, `roll`, `pitch` e `yaw`. O mundo usa
passo de `1 ms`, alvo de tempo real `1,0` e gravidade `-9,80665 m/s²`. Nesta
etapa, apenas `/clock` atravessa o `ros_gz_bridge`; controle, odometria e
sensores continuam deliberadamente ausentes.

## Limites do baseline

As dimensões, massas, inércias e poses foram reorganizadas e validadas
numericamente, mas continuam sendo um baseline derivado do CAD e do histórico.
Antes do hardware real, raio das rodas, wheelbase, bitola, massa e extrínsecas
dos sensores devem ser medidos no AMR e registrados em `docs/hardware.md`.

As malhas das rodas foram exportadas no referencial global do CAD. O XACRO
aplica offsets explícitos para recentrá-las no frame de cada junta; os arquivos
STL originais permanecem inalterados.

Os centros das rodas preservam a pequena assimetria medida no CAD, com bitola
média aproximada de `0,5481 m`. O raio geométrico promovido é `0,0475 m`, e a
colisão simplificada do chassi acompanha o envelope vertical da malha. Damping
e atrito específicos do Gazebo não pertencem a este modelo neutro.
