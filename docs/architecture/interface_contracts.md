# Contratos de Interfaces do AMR

Este documento transforma o [mapa macro](amr_architecture_map.md) em contratos
de trabalho. Ele distingue o que o código usa hoje do desenho alvo; nomes
marcados como **propostos** ainda não devem ser tratados como API estável.

## Perfis e Fonte de Tempo

| Perfil | Entrada principal | Relógio | Atuador | Estado |
| --- | --- | --- | --- | --- |
| `sim` | `dgbot_bringup/sim.launch.py` | `/clock`, `use_sim_time=true` | Gazebo | Implementado; dependências ausentes neste host |
| `real_sensors` | `dgbot_bringup/real_sensors.launch.py` | relógio do sistema | Nenhum | Implementado para bancada |
| `real` | futuro `real.launch.py` | relógio do sistema | CLP/drives | Não implementado |
| `hybrid` | futuro `hybrid.launch.py` | declarado por cenário | declarado por cenário | Não implementado |

Um cenário `hybrid` só é válido quando documenta explicitamente fontes de
`/clock`, `/scan`, odometria, TF e comando, além de dizer se existe atuador real.

## Tópicos Atuais

| Tópico | Tipo | Produtor atual | Consumidores | Observação |
| --- | --- | --- | --- | --- |
| `/clock` | `rosgraph_msgs/msg/Clock` | Gazebo no perfil `sim` | nós com `use_sim_time` | Não existe no perfil real |
| `/scan` | `sensor_msgs/msg/LaserScan` | Gazebo via bridge ou OLEI via UDP | SLAM, costmaps, collision monitor, RViz | Mesmo contrato ROS para fonte sim/real |
| `/imu/data` | `sensor_msgs/msg/Imu` | Gazebo via bridge | EKF | IMU real ainda não integrada |
| `/odom` | `nav_msgs/msg/Odometry` | plugin Mecanum do Gazebo | EKF, Nav2 e validador | Fonte real ainda não definida |
| `/odometry/filtered` | `nav_msgs/msg/Odometry` | `ekf_filter_node` | nenhum consumidor consolidado | Nav2 ainda aponta para `/odom` |
| `/map` | `nav_msgs/msg/OccupancyGrid` | SLAM Toolbox | Nav2 e RViz | Fluxo atual está em modo `mapping` |
| `/tf` | `tf2_msgs/msg/TFMessage` | Gazebo, EKF, SLAM e demais broadcasters | stack espacial | Há risco de autoridade duplicada |
| `/tf_static` | `tf2_msgs/msg/TFMessage` | `robot_state_publisher` e drivers | stack espacial | D455 pode disputar TF com URDF |
| `/cmd_vel` | `geometry_msgs/msg/Twist` | Nav2/collision monitor, validador e watchdog | Gazebo; backend real futuro | Contrato atual é ambíguo e não é seguro |
| `/emergency_stop` | `std_msgs/msg/Bool` | watchdog protótipo | sem consumidor final | Sem latch/reset ou integração física validados |
| câmera simulada | `Image`, `PointCloud2`, `CameraInfo` | Gazebo via bridge | RViz/percepção futura | `/camera/image_raw`, `/camera/depth_image`, `/camera/points` |
| câmera real | `Image`, `PointCloud2` | `realsense2_camera` | RViz/percepção futura | namespace atual começa em `/camera/camera/` |

Para conferir o contrato vivo:

```bash
ros2 topic list -t
ros2 topic info --verbose /scan
ros2 topic info --verbose /cmd_vel
```

## Cadeia TF

Cadeia conceitual:

```text
map -> odom -> base_footprint -> base_link -> laser_frame
                                      `----> camera_link -> frames ópticos
```

| Transformação | Autoridade desejada | Situação atual |
| --- | --- | --- |
| `map -> odom` | SLAM durante mapping; localizador durante operação em mapa | SLAM Toolbox no perfil sim |
| `odom -> base_footprint` | uma única fonte escolhida entre odometria bruta e EKF | Gazebo e EKF podem concorrer |
| `base_footprint -> base_link` | `robot_state_publisher` | definida no Xacro |
| `base_link -> laser_frame` | `robot_state_publisher`, após medida física | definida no Xacro |
| `base_link -> camera_link` | uma autoridade definida após calibração | URDF e driver RealSense precisam ser reconciliados |

Gates para aceitar TF:

- nenhuma transformação dinâmica com duas autoridades;
- timestamps coerentes com o perfil;
- todos os frames de mensagem existem na árvore;
- orientação dos sensores bate com observação física;
- árvore continua conectada durante toda a missão.

## Qualidade do Contrato em Runtime

QoS e frequência ainda não estão congelados para todos os perfis. Até existirem
testes automatizados, confirme no grafo em vez de assumir:

| Dado | Frame/taxa hoje conhecidos | Verificação |
| --- | --- | --- |
| `/scan` real | `laser_frame`, aproximadamente 10 Hz observado em bancada | `ros2 topic info --verbose /scan` e `ros2 topic hz /scan` |
| `/odom` | `odom` → `base_footprint`; taxa depende da fonte | conferir header, child frame e frequência |
| `/imu/data` | somente simulação integrada | conferir frame, timestamp, covariância e QoS |
| câmera D455 | namespace `/camera/camera/`; aproximadamente 10 Hz observado | medir cada stream e largura de banda |
| `/cmd_vel` | sem header/timestamp no tipo `Twist` | conferir todos os publishers e timeout do consumidor |

Para sensores, o perfil QoS `sensor_data` é a primeira tentativa de diagnóstico,
não uma política final. Mudanças de QoS, taxa ou frame devem ser declaradas por
perfil e cobertas por teste.

## Contrato de Comando Alvo

O desenho recomendado separa intenção, arbitragem e backend:

```text
/cmd_vel_nav ----\
/cmd_vel_teleop ---+--> mux/prioridade --> collision + safety --> /cmd_vel_safe --> backend
/cmd_vel_test ----/                         ^
                         E-stop, timeout, limites e estado do hardware
```

Nomes finais ainda precisam de decisão, mas as propriedades são obrigatórias:

- cada entrada tem dono, prioridade e timeout;
- somente o safety publica a saída aceita pelo backend;
- ausência, dado inválido ou E-stop produzem zero e bloqueio latched;
- reset exige condição segura e ação explícita;
- backend simulado e real consomem o mesmo significado de comando;
- teleop/teste não contornam collision monitor nem safety.

No YAML atual, o collision monitor recebe `cmd_vel_smoothed` e publica
`cmd_vel`. Essa é a composição de simulação existente, não o contrato
industrial final; a saída segura proposta deve ficar depois de arbitragem,
checagem de colisão e regras de safety.

O watchdog atual não implementa esse contrato: ele assina e publica no mesmo
`/cmd_vel`, então seu próprio zero pode ser recebido como comando novo. Ele
deve permanecer fora de qualquer bringup com tração até ser substituído ou
refatorado.

## Fronteiras de Protocolo

| Origem | Destino | Protocolo/transporte | Estado |
| --- | --- | --- | --- |
| Nós ROS 2 | Nós ROS 2 | DDS/RMW | Ativo |
| Gazebo | ROS 2 | Gazebo Transport + `ros_gz_bridge` | Ativo no perfil sim |
| OLEI LR-1BS5H | NUC/driver | Ethernet, UDP porta 2368 | Driver implementado e validado em bancada |
| RealSense D455 | NUC/driver | USB 3 + librealsense | Wrapper implementado e validado em bancada |
| NUC | Delta AS228T | Modbus TCP | Planejado; sem driver ou mapa validado |
| CLP | quatro drives | CANopen/CiA 402 | Planejado; lógica externa ao workspace |
| E-stop físico | CLP/cadeia de potência | circuito de segurança a definir | Obrigatório antes de tração real |

## Parâmetros Que Não Podem Migrar Entre Perfis

- `use_sim_time`;
- arquivos de Nav2, EKF e SLAM;
- fonte e covariância da odometria;
- IP, porta e montagem de sensores;
- backend de atuação e limites de velocidade;
- autoridade TF de cada sensor;
- timeouts e políticas de safety.

Por isso launches genéricos, como `navigation.launch.py`, exigem `params_file`
e `use_sim_time` informados pelo perfil chamador.

## Decisões Abertas

1. `/odom` ou `/odometry/filtered` será a entrada oficial do Nav2?
2. Quem publica `odom -> base_footprint` em cada perfil?
3. Quais serão os nomes finais das entradas e da saída do safety?
4. O backend industrial será um `SystemInterface` de `ros2_control`, um nó
   dedicado ou uma separação entre ambos?
5. Quem publica os frames da D455 depois da calibração física?
6. Quais estados do CLP e dos drives serão expostos como tópicos, diagnósticos
   ou interfaces customizadas?

Toda resposta aprovada deve virar uma decisão em `docs/decisions/` e atualizar
o diagrama, este contrato e os testes correspondentes.
