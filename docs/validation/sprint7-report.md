# Relatório da Sprint 7 — 17 de setembro de 2026

## Resultado

**Concluída em simulação após correções.** Dois gates completos aprovados,
com `0 kg` e `20 kg` de carga simulada, mantendo todas as tolerâncias.
As reprovações iniciais estão preservadas abaixo. Não houve alteração de
massa ou dimensões visuais do robô, nem autorização de movimento físico.

## Correções e gate final

O contato de 36 roletes retos foi substituído pelo modelo de ordem reduzida
do [exemplo oficial Gazebo Sim 8](https://github.com/gazebosim/gz-sim/blob/gz-sim8/examples/worlds/mecanum_drive.sdf):
quatro contatos esféricos de raio `0,0475 m`, atrito `mu=1`, `mu2=0`,
direções diagonais expressas em `base_footprint`. A conversão URDF/SDF
preserva `gz:expressed_in`, verificada por teste. Não há plugin de drive
concorrente, teletransporte nem pose imposta: a física recebe comandos nas
quatro juntas do `ros2_control`. O piso da fábrica usa passo explícito `1 ms`.

Apenas corrigir o contato aprovou os movimentos, mas ainda produziu um
passo de pose de `0,07473 m` durante recuperação. O EKF agora usa a entrada
oficial `use_control`, com `TwistStamped` no frame corporal `base_footprint`,
para informar sua predição. O timeout `0,5 s` corresponde ao controlador;
limites/ganhos modelam a resposta simulada e não limitam atuadores. Medições
e covariâncias continuam indispensáveis, e ausência de sensores mantém
saúde falsa. Nenhum ground truth é fundido.

| Métrica | Sem carga | Carga adicional 20 kg | Limite |
|---|---:|---:|---:|
| Movimentos programados | 16 aprovados | 16 aprovados | 16 por execução |
| Maior erro relativo EKF/Gazebo por caso | `0,0004 m` | `0,0001 m` | `0,040 m` |
| Maior erro de yaw | `0,0023 rad` | `0,0026 rad` | `0,080 rad` |
| Maior parada após zero | `0,146 s` | `0,150 s` | `0,500 s` |
| Frequência em tempo simulado | `29,826 Hz` | `29,996 Hz` | `27–33 Hz` |
| Autoridades do TF alvo | 1 | 1 | 1 |
| Parada após perda de comandos/sensores | `0,482 s` | `0,479 s` | `0,650 s` |
| Maior passo de pose incluindo falhas | `0,02190 m` | `0,02200 m` | `0,050 m` |
| Reinício com pose restaurada | salto 0 medido | salto 0 medido | `0,020 m/rad` |
| Gates pytest | 2 aprovados | 2 aprovados | ambos aprovados |

Em ambas as execuções também passaram: sinais das rodas (incluindo o par
zero nas diagonais), repetibilidade, RMSE de velocidades, covariâncias
finitas/simétricas/PSD, ausência de uma entrada na partida, perdas individuais,
atrasos de `600 ms`, frame/covariância inválidos, detecção de TF duplicado e
recuperação. Os erros pequenos de pose pertencem ao modelo idealizado de
contato; não representam precisão garantida do AMR físico.

Evidências finais:

- `log/validation/sprint7_fix_prediction_20260917/summary.json`: `PASS`,
  dois testes em `78,72 s`, sem carga adicional;
- `log/validation/sprint7_fix_payload20_20260917/summary.json`: `PASS`,
  dois testes em `80,42 s`, carga adicional de `20 kg`;
- execuções anteriores reprovadas/canceladas mantidas em `log/validation/`.

## Entregas

- Perfil integrado `dgbot_localization/localization_sim.launch.py` com EKF
  oficial do `robot_localization`, fábrica, sensores, ground truth e RViz.
- Fusão planar: rodas fornecem `vx/vy`; giroscópio fornece `wz`. Ground truth
  é apenas referência de teste e nunca entra no filtro.
- Saída `/odometry/filtered`; autoridade exclusiva `odom -> base_footprint`.
  Controlador com `enable_odom_tf=false`, EKF com `publish_tf=true`.
- Monitor C++17 `localization_health_monitor`, `/localization/healthy` e
  quatro diagnósticos. Detecta entrada ausente/antiga/inválida, saída ausente
  e publishers concorrentes do TF alvo por GID DDS.
- Gate headless opt-in com domínio DDS e partição Gazebo próprios, dois
  testes independentes e encerramento apenas dos processos criados.
- Validador C++ com diagonais opcionais, comando inicial sincronizado com
  a medição e verificação de parada também contra o ground truth.
- Documentação de arquitetura, contratos, execução, falhas e reinício.
  Padrões de GUI/RViz existentes foram preservados.

## Evidências estruturais

Build de `dgbot_hardware` e `dgbot_localization` aprovado após as alterações
C++. `colcon test` executado nos quatro pacotes. `colcon test-result`:
**90 verificações, zero erros, falhas ou skips**. Essa contagem inclui wrappers
CTest; não corresponde a 88 ensaios físicos. `git diff --check` aprovado.

## Histórico anterior às correções — trajetórias `sprint7_20260917_final`

16 movimentos na fábrica: oito direções, duas repetições, `0,10 m/s` por eixo
ou `0,25 rad/s`, duração `1 s`, estabilização `1,5 s`.

| Verificação | Medição | Resultado |
|---|---:|---|
| Saída em tempo simulado | `29,997 Hz` | aprovado |
| Autoridades do TF alvo | `1` | aprovado |
| Covariâncias | finitas, simétricas, semidefinidas positivas | aprovado |
| Maior erro de posição EKF/Gazebo | `0,0350 m` | aprovado neste ensaio |
| Maior erro de yaw EKF/Gazebo | `0,0025 rad` | aprovado |
| RMSE `vx / vy / wz` | `0,01084 / 0,01007 m/s / 0,00544 rad/s` | aprovado |
| Erro primário diagonal esquerda | `0,0359 m`; limite `0,030 m` | reprovado |
| Parada após zero | `0,516 s`; limite `0,500 s` | reprovado |
| Dispersão diagonal esquerda | `0,0319 m`; limite `0,020 m` | reprovado |

No ensaio anterior `sprint7_20260917_run5`, o erro de pose atingiu `0,0482 m`
e o gate também reprovou. O validador antigo podia registrar parada dos hubs
antes da parada do chassi. As evidências históricas da Sprint 5 permanecem
históricas: não certificam o perfil ampliado de diagonais/fábrica.

## Histórico anterior às correções — falhas e reinício

Partida sem IMU e partida sem odometria foram verificadas no ensaio de
trajetórias: saúde permaneceu falsa, sem translação inventada na partida IMU-only.

O teste independente `sprint7_20260917_faults_final` passou em `29,53 s`:

- segunda autoridade TF: detectada e recuperada após remoção;
- perda IMU/odometria: saúde falsa, predição continua, variância aumenta;
- atraso de `600 ms` em cada entrada: detectado;
- frame IMU e covariância gyro Z inválidos: diagnosticados;
- cessação de comandos durante perda total: parada física em `0,488 s`;
- maior passo de posição durante falhas/recuperação: `0,04529 m`;
- reinício com pose/covariância restauradas: salto menor que `1e-8 m/rad`.

Ensaios anteriores observaram parada de `0,661 s` (limite `0,650 s`) e passo
de posição `0,05229 m` (limite `0,050 m`). A aprovação do último teste isolado
não apaga essas ocorrências nem aprova a repetibilidade do conjunto. Seu
`summary.json` mantém `result: FAIL` porque o gate de trajetórias não foi
executado/aprovado nessa seleção.

## Segurança e próximo gate

O monitor **diagnostica**, mas não bloqueia comandos nem filtra entradas antes
do EKF. No teste de parada cessou-se o produtor de comandos; o watchdog do
controlador, não o EKF, realizou a parada. Perder sensores enquanto outro
produtor continua enviando comandos não garante parada. Safety/mux/E-stop
continuam reservados à Sprint 10; não há autorização de hardware.

As correções foram verificadas com **os dois testes juntos**, sem relaxar
limites, incluindo recuperação após perda total. O próximo gate é SLAM 2D
na Sprint 8. Este aceite não certifica dinâmica individual dos rolamentos,
deformação da borracha, escorregamento real, capacidade de carga ou limites
dos motores. A segurança operacional e o AMR físico exigem seus gates próprios.
O contato esférico tem envelope lateral diferente da roda real; não certifica
flancos/degraus. O futuro footprint simulado deve considerar essa colisão,
sem confundi-la com as dimensões medidas para o footprint do robô físico.

Execução e comandos: [validação da localização](localization.md).
Logs históricos locais: `log/validation/sprint7_20260917_final/` e
`log/validation/sprint7_20260917_faults_final/`.
