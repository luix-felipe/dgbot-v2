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
