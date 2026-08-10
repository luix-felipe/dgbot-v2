# dgbot_hardware

Integração de movimento do DGBOT-V2 com `ros2_control`.

## Escopo da Sprint 4

- perfil `mock` com `mock_components/GenericSystem`;
- perfil `sim` com `gz_ros2_control/GazeboSimSystem`;
- interfaces de velocidade das quatro rodas;
- `joint_state_broadcaster`;
- `mecanum_drive_controller`;
- testes de interfaces, ordem das rodas e ciclo de vida dos controladores.

O pacote não contém um driver industrial nesta etapa. O futuro backend real
será implementado em C++ somente depois dos gates de comunicação e safety.

## Organização

```text
config/  parâmetros do controller manager e dos controladores
launch/  entradas isoladas dos perfis mock e sim
test/    testes estruturais e de integração
urdf/    sobreposições ros2_control para o modelo neutro
```

O modelo físico permanece em `dgbot_description`, sem plugins de controle ou
simulação. Somente uma sobreposição de backend pode ser carregada por execução.

## Perfil mock

O mock carrega `mock_components/GenericSystem`, sem Gazebo e usando o relógio
do sistema:

```bash
ros2 launch dgbot_hardware mock_control.launch.py
```

Ele valida as interfaces, o carregamento dos controladores, os nomes e sinais
das rodas e a odometria em loopback. Não valida contato, massa ou atrito.

## Perfil sim

O perfil sim reutiliza o mundo mínimo validado e carrega somente
`gz_ros2_control/GazeboSimSystem` como backend das juntas:

```bash
ros2 launch dgbot_hardware sim_control.launch.py
```

Para executar sem cliente gráfico:

```bash
ros2 launch dgbot_hardware sim_control.launch.py headless:=true gui:=false
```

## Interfaces

```text
cmd_vel/safe                              TwistStamped de entrada
mecanum_drive_controller/reference       entrada interna remapeada
joint_states                              posição/velocidade das quatro rodas
odom/raw                                  odometria de rodas
/tf                                       odom -> base_footprint nesta etapa
```

O timeout de referência de `0.5 s` e a taxa de controle de `100 Hz` são
baselines de software para mock/sim, não parâmetros autorizados para os drives
reais. A Sprint 10 permanece responsável pela cadeia de comando segura.

## Diagnóstico

```bash
ros2 control list_hardware_components
ros2 control list_hardware_interfaces
ros2 control list_controllers
ros2 topic echo /joint_states --once
ros2 topic echo /odom/raw --once
```
