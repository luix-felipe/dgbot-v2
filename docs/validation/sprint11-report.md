# Relatório de aceite — Sprint 11

**Data:** 21 de outubro de 2026  
**Resultado:** aprovada para software, mock e simulação, com os limites abaixo  
**Escopo:** software, backend mock e Gazebo; sem autoridade no AMR físico

## Entrega

`dgbot_bringup` oferece seis launches pequenos, com sete pares modo/backend:
description/mock, base/mock, base/sim, sim/sim, localization/sim, slam/sim e
navigation/sim. Políticas `mock.yaml` e `sim.yaml` separam relógios e timeouts.
`real`, `hybrid`, recursos ausentes, políticas inválidas e grafo ocupado são
recusados sem fallback para configuração simulada.

O supervisor C++ publica prontidão/diagnóstico e expõe health, arm e shutdown.
Safety começa desabilitado e só é habilitado depois das entradas obrigatórias.
Perda de saúde mantém o movimento inibido até armamento explícito. O supervisor
não publica velocidades: `command_safety` continua sendo a única autoridade
de `/cmd_vel/safe`; mensagens, TF, controlador Mecanum e APIs anteriores foram
preservados. Launches de domínio continuam disponíveis.

O shutdown coordenado confirma rodas/odom paradas, desativa e confirma o drive
inativo, depois o broadcaster, e somente então encerra os processos. Falha de
confirmação mantém `shutdown_failed`, sem declarar sucesso. `Ctrl+C` usa o
encerramento nativo do ROS launch, não essa sequência assíncrona completa.

## Evidências

Build isolado de sete pacotes, com instalação das alterações finais. A suíte
padrão registrou **178 testes, zero erros/falhas/skips**, em sete pacotes. As
seis interfaces de launch passaram em `--show-args`.

O gate final de perfis passou em **10 cenários, 180,43 s**: todos os sete pares
modo/backend chegaram a ready e encerraram em ordem, sem servidor Gazebo
órfão; os outros três validaram E-stop/reset/rearme e shutdown em movimento,
recusa de segundo perfil e timeout de partida sem habilitar a saída.

A regressão integral Nav2 pelo novo entrypoint passou: **4 casos em 287,36 s**.
As duas cargas completaram A -> B -> A, com movimento lateral, TF exclusivo,
parada final e shutdown coordenado.

| Carga | Máx. XY map | Máx. yaw map | Máx. XY world | Máx. yaw world |
|---:|---:|---:|---:|---:|
| 0 kg | 0,08562 m | 0,08998 rad | 0,10726 m | 0,09720 rad |
| 20 kg | 0,07741 m | 0,08920 rad | 0,07526 m | 0,09222 rad |

Limites: `0,15 m/rad` em map; `0,25 m` / `0,15 rad` em world. O cenário de
falhas confirmou cancelamento, perda de scan com parada em `0,286 s` simulados,
recuperação sem rearme automático, armamento explícito, obstáculo real no
Gazebo marcado no costmap, parada por collision monitor e timeout de missão.
O cenário DDS sintético confirmou intenções inválidas, watchdog de comando
(`0,280 s`), relógio congelado e desabilitação mantida.

Resumos: [perfis](sprint11/profiles-summary.json) e
[navegação integrada](sprint11/navigation-summary.json);
[manifesto e versões](sprint11/manifest.json). Reprodução em
[validação do bringup](bringup.md); desenho em
[arquitetura do bringup](../architecture/bringup.md).

## Problemas encontrados e limites

- O wrapper com shell do servidor Gazebo deixava processos órfãos. O launch
  agora possui diretamente `gz sim`, e o gate verifica o servidor real após
  o término. O callback também evita shutdown duplicado no adaptador lifecycle
  do Jazzy.
- O WSL estava usando `llvmpipe`, sem aceleração. A instrumentação mediu pausas
  reais de `/clock` acima de `0,35 s`, e o supervisor corretamente inibiu a
  saída. `LP_NUM_THREADS=2` e EGL com renderização por CPU não resolveram o
  problema. A seleção local `GALLIUM_DRIVER=d3d12` confirmou GPU AMD no OpenGL
  e no Ogre e permitiu concluir as missões, sem relaxar watchdogs ou modificar
  sensores. Essa seleção é específica deste ambiente, não padrão global.
- No ensaio D3D12/EGL, o servidor Gazebo precisou de escalonamento até SIGKILL
  pelo ROS launch durante a finalização do renderizador, **depois** da parada
  confirmada, dos dois controladores inativos e do estado stopped. O shutdown
  coordenado terminou; isso não equivale a saída graciosa do renderizador.
- Ao terminar uma missão, o runner desabilita Nav2; o bringup deixa ready por
  projeto, mesmo no sucesso. Uma nova missão exige reabilitar a fonte e armar
  novamente. Nenhum rearme automático foi introduzido.
- O diagnóstico inicial dos perfis com sensores exige LiDAR e IMU. Saúde
  individual de todas as saídas da câmera não é afirmada por este supervisor.
  Perfis físicos, multi-robô, CLP/relé/STO e certificação NR-12 não são aprovados.

## Decisão

Os critérios de saída da Sprint 11 foram atendidos nos backends implementados.
A inspeção final não encontrou servidores Gazebo ou nós supervisor/safety/
controle dos ensaios ainda em execução. A Sprint 12 pode iniciar a comunicação
industrial **sem autoridade de movimento**, conforme seu escopo; este aceite
não autoriza atuação no AMR físico.
