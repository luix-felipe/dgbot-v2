# Estimação de Estado Local

O pacote `dgbot_localization` implementa a primeira estimativa contínua do
DGBOT-V2 com o `ekf_node` oficial do `robot_localization`.

## Fluxo de dados

```text
odom/raw ── vx, vy ──┐
                     ├── ekf_filter_node ──> odometry/filtered
imu/data ── wz ──────┘           │
                                 └──> odom -> base_footprint
```

`/cmd_vel/safe` também informa a etapa de predição (`use_control=true`),
sem ser uma medição ou uma nova autoridade de TF. O comando é `TwistStamped`
em `base_footprint` e usa o relógio da simulação. O EKF oficial exige esse
frame corporal ou frame vazio; não transforma automaticamente um comando
carimbado em `base_link`. Produtores do DGBOT usam `base_footprint`.

O timeout de controle é `0,5 s`, igual ao watchdog de referência do
controlador. Ao expirar, a predição passa a modelar desaceleração para zero,
em vez de extrapolar indefinidamente o movimento durante a perda de entradas.
Limites de predição (`0,5 m/s²`, `1,5 rad/s²`) e ganhos (`10 s⁻¹`) são
provisórios de simulação: não limitam atuadores nem certificam parada real.
As covariâncias continuam crescendo sem correções e a saúde permanece falsa.

No launch `localization_sim.launch.py`, o parâmetro `enable_odom_tf` do
controlador é forçado para `false`. O EKF usa `publish_tf: true`; portanto há
uma única autoridade para `odom -> base_footprint`. Perfis de rodas/sensores
sem EKF mantêm `enable_odom_tf: true` por padrão; não devem executar junto com
um perfil EKF no mesmo grafo.

## Variáveis fundidas

A ordem de estado usada pelo `robot_localization` é:

```text
x y z roll pitch yaw vx vy vz vroll vpitch vyaw ax ay az
```

O baseline funde somente:

| Entrada | Variáveis | Motivo |
|---|---|---|
| `/odom/raw` | `vx`, `vy` | conserva a velocidade holonômica e evita fundir pose e velocidade derivadas dos mesmos encoders |
| `/imu/data` | `vyaw` (`angular_velocity.z`) | corrige a rotação sem presumir yaw absoluto/magnetômetro |

Yaw das rodas não é fundido junto com yaw rate da IMU. Orientação absoluta e
aceleração da IMU também ficam fora do baseline. Isso reduz dupla contagem e
evita assumir uma referência mundial ainda não calibrada.

## Frames e saída

- `world_frame: odom`: estimativa local contínua, apropriada ao controle local;
- `base_link_frame: base_footprint`: frame planar do AMR;
- `/odometry/filtered`: estimativa consumida pelos perfis de SLAM e Nav2;
- `map -> odom`: ausente no perfil EKF isolado; o
  [perfil de mapeamento](mapping.md) usa SLAM como autoridade, enquanto o
  [perfil de navegação](navigation.md) usa AMCL. São alternativas, nunca duas
  autoridades simultâneas.

O perfil é bidimensional (`two_d_mode: true`) e publica a 30 Hz. Após 0,2 s
sem correções, o EKF executa predição. A ausência individual de uma fonte não
deve ser inferida pela frequência de saída: outras fontes podem continuar
atualizando o filtro. A perda não implica parada do robô.

## Saúde e reinício

O nó C++ `localization_health_monitor` verifica separadamente odometria bruta,
IMU, saída do EKF e o TF alvo. Publica `/localization/healthy` (Bool,
transient-local) e quatro estados em `/diagnostics`. Detecta ausência,
timestamp antigo/futuro, interrupção em tempo real, frame inválido,
valor/covariância inválidos e mais de um publisher ativo de
`odom -> base_footprint`. Os TFs de rodas/sensores não entram nessa contagem.

O monitor roda a 10 Hz; seu estado começa falso. O limite de idade é `0,3 s`
em tempo ROS, com watchdog de `1 s` em tempo real para detectar inclusive
streams/relógio congelados. Não existe publicação de comandos nesse nó;
`dgbot_safety`, integrado ao launch desde a Sprint 10, mantém a autoridade.

Transições para erro também são registradas em log pelo próprio monitor,
com motivo e stamps recebido/aceito. Bool e DiagnosticArray são tópicos
distintos e seus callbacks podem chegar em ordens diferentes; o log registra
a decisão na origem, sem alterar validade, recuperação ou watchdogs.

O EKF não é reiniciado automaticamente: uma origem zero inesperada invalidaria
a navegação. Em reinício do nó com mundo preservado, pare o robô e restaure a
pose/covariância pelo serviço `/set_pose` antes de reabrir as entradas. A
validação automatizada exercita esse procedimento sem salto de origem.

## Covariâncias

`odom/raw` já traz as variâncias definidas no controlador: `vx=0,02`,
`vy=0,08` e `vyaw=0,08`. O EKF usa apenas as duas primeiras. O IMU simulado
possui ruído gaussiano explícito de `2e-4 rad/s` nos giroscópios e
`1,7e-2 m/s²` nos acelerômetros; apenas o giroscópio Z entra no filtro.

A matriz de processo usa a forma diagonal aceita pelo `robot_localization`.
As incertezas laterais são maiores que as longitudinais por causa dos roletes
passivos e da derrapagem Mecanum. Todos esses números são baseline de
simulação: o hardware físico exigirá identificação e calibração próprias.

O procedimento operacional está em
[Validação da localização e EKF](../validation/localization.md).

## Transição física planejada — Sprint 15

O [plano da Sprint 15](../sprints.md#sprint-15--localização-e-navegação-reais)
propõe perfil físico separado, baseado em medições de rodas/IMU e TF
calibrados, com controle preditivo inicialmente desabilitado e critérios
quantitativos de drift/reinício. Não altera `ekf.yaml` nesta revisão.

Desde a entrega offline de 03/11/2026, o monitor verifica avanço do stamp
por meio do núcleo C++ `Acquisition`; callback com stamp repetido/regressivo,
inválido ou vencido não renova a aquisição/chegada válida. O teste DDS injeta
uma IMU congelada enquanto odometria/EKF/TF continuam chegando.

Isso não prova que um driver não carimbou novamente dado velho: contadores
de aquisição, origem/sessão e calibração físicos dependem de 13/14. Entrada
estacionária pode ter valores constantes e stamps novos legítimos. Covariâncias,
prazos e pesos atuais não constituem aceite físico. Procedimento em
[validação de autonomia](../validation/autonomy.md).

## Registro temporal passivo

`timing_recorder`, C++ no próprio `dgbot_localization`, é um instrumento
opcional para `sim`/`fixture`, não outro monitor de prontidão. Não possui
publicadores ROS, clientes de serviço ou comandos; rosout, eventos/serviços
de parâmetros e o serviço de descrição de tipo ficam desabilitados. Seu
wall timer e `/clock` observado são independentes: congelar o relógio ROS
não congela a captura. Não é iniciado por padrão nos launches operacionais.

Registra JSONL com relógio, stamps de rodas/IMU/EKF/scan e TFs selecionados,
decisões do monitor e chegadas de `localization/healthy`, `navigation/ready`
e `system/ready`. O monitor acrescenta sequência, início local, stamps
recebido/aceito, contagem aceita e clocks da decisão, sem alterar sua regra
de saúde ou ordem Bool/DiagnosticArray. O gravador não valida novamente
inércia, covariância ou calibração; evolução de stamp observada não equivale
a aquisição aceita pelo watchdog.

`scripts/analyze_timing.py` correlaciona transições true→false com diagnósticos
anteriores **e posteriores** numa janela explícita. A ordem de chegada de
callbacks não demonstra causalidade; Bool retido não tem idade de aquisição.
Gaps do observador também são medidos: não atribuir uma pausa automaticamente
ao Gazebo, GPU, sensor ou rede. A captura adiciona carga de CPU/IO e usa QoS
best-effort para medições/diagnósticos, sem garantia de ausência de perda DDS.

Os harnesses de localização, SLAM e Nav2 iniciam o gravador após o preflight,
antes do backend, e o encerram por último. Produzem `timing.jsonl` e
`timing-summary.json` ao lado dos logs. Erros/limites da captura são explícitos
no resumo e não mudam o resultado original da dinâmica. A integração desses
harnesses ainda exige execução no host de simulação; não equivale a fechar as
três reprovações integradas anteriores. Procedimento e esquema:
[diagnóstico passivo](../validation/localization.md#diagnóstico-passivo-e-correlação-temporal).

## Replay sintético do núcleo EKF

A preparação pré-NUC acrescenta `test_ekf_replay`, GTest C++ que liga a
biblioteca oficial `robot_localization::Ekf` e usa máscaras, matrizes e
sensor_timeout de `ekf.yaml`, mais os prazos de `health.yaml`. Não altera
esses arquivos. Reproduz sequências finitas de medidas hipotéticas **em
memória**, sem importar bags ou medições físicas, chamar `rclcpp::init`,
criar nós, DDS, TF, controle ou serviços. É teste do algoritmo, não um novo
launch de localização e não um player de arquivos do usuário.

O ensaio não configura controle preditivo: o núcleo permanece sem controle,
embora `use_control=true` continue no perfil simulado. As medidas já estão
em coordenadas corporais/planares e incluem restrições planas de fixture;
conversões de frames, filas/stamps do RosFilter, publicação e reset por
salto de relógio não são exercitados. A biblioteca upstream não foi copiada.

O watchdog `Acquisition` observa as mesmas sequências independentemente;
não filtra entradas para o EKF. Estimativa/predição continuar disponível
durante dropout não renova aquisição nem concede prontidão física. O teste
de relógio congelado usa tempos ROS/steady numéricos, não interrompe o
relógio de um nó real. Limites e oráculos:
[replay em memória](../validation/localization.md#replay-sintético-em-memória--pré-nuc).
