# dgbot_hardware

Integração de movimento do DGBOT-V2 com `ros2_control`.

## Escopo das Sprints 4 e 5

- perfil `mock` com `mock_components/GenericSystem`;
- perfil `sim` com `gz_ros2_control/GazeboSimSystem`;
- interfaces de velocidade das quatro rodas;
- `joint_state_broadcaster`;
- `mecanum_drive_controller`;
- testes de interfaces, ordem das rodas e ciclo de vida dos controladores.
- validador C++ de movimento, odometria, TF, parada e repetibilidade;
- ground truth isolado e contato físico dos roletes no perfil Gazebo;
- covariâncias iniciais explícitas para `odom/raw`.

O pacote contém o monitor industrial somente leitura da Sprint 12 e o
protótipo C++ de tração offline da Sprint 13. Não contém mapa físico aprovado
ou backend de tração liberado para o AMR; isso depende dos gates de comunicação
e safety.

## Comissionamento somente leitura — Sprint 12

```bash
ros2 launch dgbot_bringup commissioning.launch.py
ros2 service call /hardware/plc/health std_srvs/srv/Trigger '{}'
```

O comando inicia cliente e servidor Modbus TCP sintéticos em 127.0.0.1,
sem controladores ou armamento. O runtime é C++; somente launches e testes
offline usam Python. Dependências: `libmodbus-dev` e `libyaml-cpp-dev`.
Arquitetura, schema do mapa e barreiras: `docs/architecture/industrial.md`.
Reprodução e pré-requisitos físicos: `docs/validation/industrial.md`, na raiz.
Nenhum endereço da fixture deve ser usado no Delta AS228T por suposição.

## Organização

```text
config/  parâmetros do controller manager e dos controladores
include/ interface C++ do validador de movimento
launch/  entradas isoladas dos perfis mock e sim
src/     implementação C++ do validador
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

Para simular uma carga útil, informe sua massa em quilogramas:

```bash
ros2 launch dgbot_hardware sim_control.launch.py payload_mass:=20.0
```

O controlador usa o raio promovido de `0,0475 m` e `lx + ly = 0,500551 m`,
com a meia bitola média do CAD. O Gazebo usa contato de raio constante e
atrito direcional Mecanum, baseado no exemplo oficial do Sim 8. Os roletes
detalhados são visuais, sem 36 juntas passivas adicionais. Esses valores
ainda precisam de calibração no AMR físico.

## Validação automática

```bash
ros2 launch dgbot_hardware validate_motion.launch.py backend:=mock
ros2 launch dgbot_hardware validate_motion.launch.py backend:=sim
```

O validador executa frente, trás, esquerda, direita e as duas rotações, duas
vezes cada. Ele exige odometria, estados das juntas e TF; no Gazebo também
compara com ground truth. A sequência publica `TwistStamped` temporizado,
termina com comando zero e retorna pass/fail. Limites e resultados estão em
`docs/validation/motion.md`.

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
reais. A cadeia lógica da Sprint 10 está implementada em `dgbot_safety`, mas
os permissivos e dispositivos físicos continuam obrigatórios antes da tração real.

## Diagnóstico

```bash
ros2 control list_hardware_components
ros2 control list_hardware_interfaces
ros2 control list_controllers
ros2 topic echo /joint_states --once
ros2 topic echo /odom/raw --once
```
## Sprint 13: protótipo de tração

`dgbot_hardware/DgbotSystem` é um plugin C++ ros2_control disponível somente
para protocolo sintético TCP em `127.0.0.1`. Não há mapa de escrita Delta,
perfil físico liberado ou substituição do cliente somente leitura.

Contrato e pendências: [arquitetura industrial](../../../docs/architecture/industrial.md#tração--protótipo-offline-da-sprint-13).
Procedimento de teste: [validação industrial](../../../docs/validation/industrial.md#tração-offline--sprint-13).
