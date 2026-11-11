# Bringup e perfis — Sprint 11

`dgbot_bringup` é o ponto de entrada integrado do workspace. Os launches Python
compõem os pacotes de domínio já validados. O nó C++ `system_supervisor`
observa a prontidão e coordena a habilitação e o encerramento.

## Perfis disponíveis

| Launch | Backend | Componentes | Autoridades TF |
|---|---|---|---|
| `description.launch.py` | `mock` (política sem atuadores) | descrição, joint-state publisher e RViz opcional | RSP apenas |
| `base.launch.py` | `mock` ou `sim` | rodas, controlador Mecanum e safety; Gazebo mínimo se sim | controlador: odom -> base_footprint |
| `sim.launch.py` | `sim` | fábrica, rodas, sensores, safety e RViz opcional | controlador: odom -> base_footprint |
| `localization.launch.py` | `sim` | fábrica, sensores, EKF, monitor de localização e safety | EKF: odom -> base_footprint |
| `slam.launch.py` | `sim` | localização local + SLAM Toolbox e filtro de scan | SLAM: map -> odom; EKF: odom -> base_footprint |
| `navigation.launch.py` | `sim` | localização local + mapa aprovado, AMCL e Nav2 | AMCL: map -> odom; EKF: odom -> base_footprint |

O modo `localization` estima o estado local pelo EKF; a localização global em
mapa salvo está no perfil `navigation`. `real`, `hybrid` e combinações ainda
não implementadas são rejeitados, sem fallback. O perfil sim usa `/clock`; o
mock usa relógio do sistema. Os backends expõem os mesmos tópicos de rodas e
comando definidos nos contratos.

`real_sensors.launch.py` é uma entrada **bloqueada** da Sprint 14, não um
perfil operacional ou alias para simulação. Recusa os gates físicos pendentes
antes de iniciar nós. As entradas sintéticas `sensors_offline.launch.py` e
`replay_sensors.launch.py` pertencem a `dgbot_sensors`, usam o lock de domínio
compartilhado e não instanciam `system_supervisor` nem liberam `/system/ready`.
Procedimento: [validação de sensores](../validation/sensors.md).

As entradas `localization_real`, `mapping_real`, `navigation_real` e
`mission_real` também são recusas explícitas de gates pendentes, não perfis
físicos implementados. `autonomy_offline.launch.py`, em `dgbot_navigation`,
é uma bancada sintética separada, com lock compartilhado e sem supervisor
de tração. Não publica `/system/ready`; ver
[autonomia offline](../validation/autonomy.md).

Os launches pequenos delegam a política comum ao módulo Python
`dgbot_bringup.profiles`. `config/mock.yaml` e `config/sim.yaml` separam
backend, relógio e timeouts de supervisão. Parâmetros de controle, sensores e
estimação continuam nos pacotes responsáveis, evitando cópias divergentes.

## Partida

Antes de iniciar os processos, o launch valida a combinação modo/backend, o
arquivo de política, payload de 0–20 kg, dependências e recursos instalados.
Uma descoberta DDS finita rejeita um grafo que já contenha autoridades do
robô. Essa verificação usa o executor/contexto próprios e não publica comando.
Um lock de processo por usuário/domínio DDS também impede partidas locais
concorrentes antes da descoberta. O lock é liberado pelo sistema operacional
quando o launch termina. O bringup permanece mono-robô por domínio DDS.

O preflight observa nós, publicadores críticos e a disponibilidade do servidor
de commissioning
`/hardware/plc/health` durante a janela existente de três segundos. Uma
autoridade incompatível é recusada na primeira detecção, sem aguardar apenas
o snapshot final; o serviço identifica também um monitor renomeado. Metadados
de publicadores de `/diagnostics` complementam a lista de nós, sem proibir
diagnóstico genérico de outros instrumentos.

A presença desse servidor é consultada com `service_is_ready()`, sem chamar
o serviço. A lista global de nomes de serviços não basta: no middleware
instalado ela também expõe o nome quando há somente clientes. Esse caso não
deve ser confundido com um monitor ativo.

Socket local indisponível, domínio efetivo divergente ou ausência do próprio
nó na consulta final impedem aprovar o grafo. O contexto recebe explicitamente
o domínio solicitado; erros de descoberta não viram aceitação. O log JSON
`DGBOT preflight` registra estado `clear`, `occupied` ou `unverified`, domínios,
nós observados e autoridades conflitantes. Contexto, nó e executor próprios
são encerrados mesmo quando a inicialização falha parcialmente.

Essas verificações e locks são cooperativos, não prova de ausência de peers
invisíveis/hostis nem proteção contra uma autoridade surgindo depois do
preflight. A janela não garante latência de inicialização DDS em host pausado
ou sob falha do middleware. Não substitui os gates físicos ou a proteção de
torque, e não libera os perfis `real`/`hybrid`.

O safety começa com `enabled_on_start=false`. O supervisor verifica descrição,
joint states válidos/recentes, controladores ativos, odometria, autoridade TF
única e status do safety. Perfis com sensores exigem scan e IMU recentes;
perfis EKF exigem `/localization/healthy`; SLAM/Nav2 exigem mapa e autoridade
`map -> odom`; navegação exige `/navigation/ready`.

Com as condições atendidas, `auto_arm=true` solicita habilitação ao safety,
que apaga comandos anteriores. Não há movimento automático: a missão exige
`run_mission=true`, e `/cmd_vel/test` é bloqueado por padrão. Em navegação a
fonte de teste é recusada, inclusive se solicitada no launch.

Perda de prontidão depois da partida desabilita o safety e mantém o estado
inibido. Restaurar o sensor/processo não reabilita o movimento automaticamente:
o operador chama `/system/arm` depois da recuperação. E-stop continua exigindo
o reset lógico próprio do safety antes desse armamento.

O `mission_runner` desabilita a fonte Nav2 ao terminar, inclusive no sucesso.
Consequentemente o bringup deixa ready ao fim de A -> B -> A: isso não é
falha da missão. Para outra missão no mesmo grafo, habilite novamente
`/navigation/set_enabled`, aguarde `/navigation/ready` e solicite
`/system/arm`; a próxima missão precisa de comandos novos.

## Serviços e observabilidade

| Interface | Tipo | Semântica |
|---|---|---|
| `/system/ready` | `std_msgs/Bool` | reliable/transient-local, depth 1; false até a prontidão e habilitação |
| `/system/diagnostics` | `diagnostic_msgs/DiagnosticArray` | reliable/transient-local, depth 1; modo, backend, estado, motivo e controladores |
| `/system/health` | `std_srvs/Trigger` | consulta sem efeito em atuadores; success corresponde à prontidão |
| `/system/arm` | `std_srvs/Trigger` | aceita pedido somente com componentes saudáveis; habilitação confirmada por ready |
| `/system/shutdown` | `std_srvs/Trigger` | confirma aceitação; conclusão observável no diagnóstico/log e término do launch |

## Encerramento

```text
/system/shutdown
  -> desabilitar navegação e safety
  -> confirmar rodas/odom zero por 0,30 s de parede
  -> desativar mecanum_drive_controller e confirmar inactive
  -> desativar joint_state_broadcaster e confirmar inactive
  -> publicar stopped e encerrar supervisor
  -> OnProcessExit encerra os processos do launch
```

O supervisor nunca publica `/cmd_vel/safe`: utiliza os serviços do safety e do
controller manager. Se não confirmar a parada/desativação no timeout, mantém
o grafo disponível com `shutdown_failed`, sem declarar sucesso.

A confirmação exige velocidades das rodas abaixo de `0,10 rad/s` e velocidade
linear/angular da odometria abaixo de `0,02 m/s` / `0,02 rad/s`, com dados
recentes. O launch de simulação controla diretamente `gz sim`, sem shell
intermediário; o aceite também procura servidores Gazebo órfãos após o término.
O callback de saída não emite um segundo shutdown quando o ROS launch já está
encerrando, preservando o adaptador lifecycle do Jazzy.

`Ctrl+C`, SIGTERM e morte abrupta usam o encerramento padrão do ROS launch,
com o timeout independente do controlador e a desativação do backend. Esses
sinais não executam a sequência assíncrona completa acima. Para um
encerramento coordenado verificável, use `/system/shutdown`.

As transições dos controladores usam o serviço oficial
[SwitchController do ros2_control Jazzy](https://control.ros.org/jazzy/doc/ros2_control/ros2controlcli/doc/userdoc.html#switch-controllers).
O bringup não implementa um novo controlador, EKF ou servidor Nav2.
