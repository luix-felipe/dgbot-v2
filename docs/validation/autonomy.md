# Autonomia offline e gates físicos — Sprint 15

## Estado

Entrega parcial em **03/11/2026**, baseada em `1cc6f6b` com alterações locais.
Implementa o subescopo de software de 15A e parte de 15B. **Não conclui a
Sprint 15**: permissivos/supervisor de tração, drivers/calibração de sensores,
footprint/carga e aceites físicos de 13/14 continuam pendentes. Nenhum CLP,
drive, USB/sensor físico ou firmware foi acessado/alterado nesta entrega.

Não existem `ekf_real.yaml`, `nav2_real.yaml`, mapa real aprovado ou missão
física liberada. Os launches `localization_real`, `mapping_real`,
`navigation_real` e `mission_real` recusam execução antes de iniciar processos.
`real`, `hybrid` e `real-sensors` continuam bloqueados no Make.

## Implementação

- `dgbot_localization/Acquisition`: núcleo C++ de validade temporal. Stamp
  repetido/regressivo, inválido, antigo/futuro ou conteúdo inválido não renova
  aquisição/chegada válida. Prazo de chegada usa relógio monotônico.
- `localization_health_monitor`: reutiliza o núcleo em odometria bruta, IMU,
  saída do EKF e TF local. Continua passivo; não reseta EKF, habilita safety
  ou publica comandos. Conteúdo estacionário com aquisição nova continua válido.
- `offline_navigation_guard`: C++ puro no núcleo e nó ROS separado. Valida
  evidências de fixture, origem, lease e intenção; inicia desabilitado e
  trava falhas durante habilitação, sem rearme por retorno de callbacks.
- `offline_mission_runner`: cliente C++ de NavigateToPose, sem publicação
  de velocidade. Inicia IDLE e requer serviço de partida explícita; publica
  lease com sequência/sessão/mapa/UUID, aplica prazos finitos e cancela aceitação
  tardia se a missão já terminou. Servidor de action existe somente nos testes.
- `planner_probe`: executável compilado somente com testes habilitados. Usa
  os plugins upstream instalados NavFn e Smac Lattice, com costmap em memória,
  sem controller, action de movimento ou publicação de velocidade.

O guard e o cliente aceitam exclusivamente `source_mode=fixture`, identidade
`synthetic-autonomy-v1`, tempo de sistema e namespace `/autonomy/offline`.
`map_id=synthetic-map-v1` e `session_id=synthetic-aba-v1` são identificadores
de fixture, não hashes de mapa físico ou autenticação de um equipamento.
As poses A/B/A são hipotéticas em `fixture_map` e não vêm de `sim-v001`.

O protocolo está em [contratos v0.9](../contracts.md#instrumentação-sintética-da-sprint-15).
`evidence` transporta oito alegações sintéticas de prontidão, com stamp de
aquisição próprio por componente; um envelope recém-carimbado não as torna
novas. Isso testa a lógica do gate, **não substitui validação dos dados
brutos e contadores de aquisição físicos** de 13/14. A política em
`config/offline_autonomy.yaml` contém apenas tolerâncias/envelopes sintéticos.

O gate publica somente `approved_intent` no namespace de ensaio, sempre em
`fixture_base`; saída não nula preserva o stamp original. Nunca publica em
`/cmd_vel/nav`, `/cmd_vel/safe`, `/system/ready`, juntas ou odometria do robô.
Não remapear essa saída para o controlador ou para safety. Diagnóstico inclui
`physical_release=false` mesmo quando o ensaio está pronto.

Perda de lease continua bloqueante se o action server ainda produz comandos.
Mudança de publicador exige reiniciar a sessão. Reset de falha temporal só é
possível desabilitado, com entradas válidas e lease IDLE, e **não habilita**
o gate. Completar/cancelar missão desabilita; nova intenção é exigida após
habilitação/transição de goal. Confirmação de action/cancel/serviço não é
comprovação de parada física.

## Uso sem dispositivos

```bash
make build PACKAGES=dgbot_bringup
make test
make test-tools
ROS_DOMAIN_ID=192 make autonomy-offline
```

O último comando inicia somente o gate desabilitado e cliente IDLE. Não
cria dados de fixture, servidor de action, mapa, Nav2 ou missão automática;
portanto prontidão falsa é esperada. Em outro terminal com ROS/overlay:

```bash
source /opt/ros/jazzy/setup.bash
source install/setup.bash
export ROS_DOMAIN_ID=192
export ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST
ros2 topic echo /autonomy/offline/status
ros2 service call /autonomy/offline/health std_srvs/srv/Trigger '{}'
```

O Make não encaminha `AUTO_ARM`/argumentos arbitrários de launch e recusa
BACKEND nessa bancada. Preflight exige domínio local exclusivo, socket
funcional, lock compartilhado e ausência de autoridades de robô/outros
ensaios. Locks/preflight são proteções cooperativas, não barreira contra
processos hostis ou substitutos do isolamento físico de torque.

## Testes e CI

O reforço da infraestrutura anterior à migração para o NUC está descrito em
[evidências independentes da CI](../development/conventions.md#evidências-independentes-da-ci).
Os novos registros por tentativa não substituem os ensaios históricos abaixo
nem tornam o gate integrado aprovado.

O gate `test_autonomy_runtime` é opt-in por `DGBOT_ENABLE_AUTONOMY_TESTS=ON`.
O runner o habilita no build de CI e seleciona em `mock`:

```bash
make ci-build
make ci-static
make ci-mock
```

Os overlays local e de CI são diferentes; executar sequencialmente no mesmo
build. Para testar apenas a bancada já compilada, sem drivers/dispositivos:

```bash
source /opt/ros/jazzy/setup.bash
source install/setup.bash
export DGBOT_VALIDATION_DIR="$PWD/artifacts/autonomy-validation"
python3 -m pytest src/autonomy/navigation/validation/test_autonomy_runtime.py \
  -q --junitxml="$DGBOT_VALIDATION_DIR/autonomy.xml"
```

A fixture possui domínio local próprio, verifica grafo isolado e encerra
apenas seus processos. A action usa `/autonomy/offline/navigate_to_pose`;
o teste de morte do cliente mantém propositalmente a action ativa e produzindo
intenção para verificar a lease. Não existe movimento de chassi nesse teste.
O teste de localização remapeia diagnóstico/saúde/TF e todas as medições para
o namespace de ensaio, sem tocar no EKF/TF de um robô em execução.

O benchmark valida a metadata das primitivas **omni**, resolução 0,05 m e
hash da versão instalada. Usa um retângulo hipotético de **0,8 × 0,3 m** e
três casos: área livre, corredor alinhado de 0,4 m e início girado/colidindo
no mesmo corredor. Não são dimensões, folgas ou limites do DGBOT físico.
O verificador independente amostra o polígono em grade de 2 × 1 cm e interpola
o caminho a até 1 cm / 0,025 rad: **não é prova contínua de volume varrido**.

## Execução local — 03/11/2026

Compilação dos sete pacotes concluída por `make build PACKAGES=dgbot_bringup`.
Resultados, versões, hashes das fontes/JUnit e medições do probe ficam no
[registro compacto](sprint15-evidence.json); logs/XML brutos estão em
`artifacts/` e `build/`, não no Git.

| Verificação | Resultado observado |
|---|---|
| `make test` | 362 casos reais estáticos/unitários, sem erros/falhas/skips; 30 wrappers CTest explicam o resumo colcon de 392 |
| Casos novos dentro dos 362 | Dez de aquisição, 19 do núcleo de gate e 25 de política/isolamento; não somar novamente |
| Ferramentas Make/Bash | 48 casos com ferramentas falsas, incluindo o alvo offline sem encaminhamento de movimento |
| DDS/action/benchmark offline | 12 casos, sem skips, incluindo launch desarmado/IDLE, A→B→A, morte do cliente, aquisição congelada, cancelamento tardio, modos/proveniência inválidos, quatro entradas físicas bloqueadas, monitor ROS alterado e planners |
| Planner smoke benchmark | Seis execuções de planner dentro de um dos 12 casos; não são seis casos JUnit adicionais ou homologação de planner |

Nos dois casos geometricamente livres, ambos os planners encontraram planos
aceitos pelo verificador amostrado. No início girado já colidindo, Lattice
recusou a partida; NavFn gerou um plano cujo footprint foi reprovado pelo
verificador. Esse caso destaca uma diferença de validação de pose inicial,
não demonstra que o pipeline NavFn+DWB seja inseguro em qualquer cenário.
Tempo registrado é uma amostra de parede por execução, sem P95/P99, análise
de carga/CPU ou transferência automática para o AMR. O planner físico ainda
precisa de escolha/benchmark com geometria, carga e condições aprovadas.

A tentativa inicial DDS foi recusada por `EPERM`; os aceites posteriores
usaram permissão para sockets locais. Um teste adicional abortou no conversor
C de mensagens da fixture porque quaternions receberam inteiros; os campos
foram corrigidos para `float64`. O monitor remanescente dessa tentativa foi
identificado por executável e ROS_LOG_DIR exatos e encerrado sem sinalizar
outros processos. A execução final do gate inteiro passou nos 12 casos.

### Regressão adicional no Gazebo

O comando direto do gate existente de localização, com `-x`, falhou em
`test_sprint7_trajectories`: o processo de movimento não terminou dentro
dos 100 s de parede previstos pelo teste. Dez das 16 medições haviam sido
aprovadas antes do encerramento; os quatro diagnósticos de localização
estavam válidos no timeout. Isso **não aprova a regressão completa** e não
permite atribuir a falha ao watchdog ou descartá-la como simples lentidão.
Nessa tentativa inicial, os limites de prazo/dinâmica não foram alterados.
Logs e JUnit da tentativa ficam em
`artifacts/sprint15-localization-sim.pu1fdM/`.

Executado separadamente, `test_sprint7_faults_and_restart` **passou** em
74,76 s: perdas/atrasos de odometria e IMU, frames/covariâncias inválidos,
autoridade TF duplicada e reinício com restauração do EKF. Evidências em
`artifacts/sprint15-localization-faults.HEwdL3/`. O `summary.json` legado
dessa execução isolada mantém `result=FAIL` porque exige também o gate de
trajetórias, que não foi selecionado; o JUnit registra um caso aprovado.
O tempo de parada observado de 0,27 s é do modelo Gazebo, não do AMR físico.

A investigação subsequente separou orçamento simulado, teto de parede e
detecção de relógio congelado no harness; a política está em
[orçamento de execução e relógios](localization.md#orçamento-de-execução-e-relógios).
As tolerâncias de dinâmica e os watchdogs do robô não foram modificados.

## Revalidação local — consolidada em 06/11/2026

As execuções de CI e Gazebo abaixo ocorreram em **03/11/2026**. Em 06/11,
foram recuperados os resultados do ensaio que ficou pendente, conferidos
193 arquivos de código/recursos contra o snapshot do último build de CI
(nenhuma divergência), executados `make doctor` e novamente os 58 testes de
ferramentas. Não houve nova execução completa de CI/Gazebo em 06/11.
Hashes, datas dos JUnit, comandos e limitações ficam no
[registro da revalidação](local-regression-evidence.json), separado do
registro histórico da entrega inicial.

### Correções e instrumentação

- O harness de localização usava 100 s de parede para uma sequência que
  exige no mínimo 40 s simulados. Agora deriva 52,4 s simulados do perfil
  existente, com teto de 240 s de parede e detecção de clock sem avanço por
  10 s. O timeout CTest de 420 s inclui os dois casos, partida e teardown.
  Os 18 testes de orçamento já integram os totais estáticos abaixo.
- `DGBOT_CI_RENDERING=software` continua sendo o padrão. A opção explícita
  `native` remove a forçagem de renderização por CPU; não troca backend ROS,
  não instala drivers nem escolhe fornecedor automaticamente. Dez testes
  novos da política já integram os 58 de ferramentas.
- O monitor C++ registra a transição para erro no ponto da decisão.
  O ensaio SLAM armazena transições de diagnóstico e drena callbacks por
  0,25 s após inibir movimento, antes de encerrar seus processos. Isso
  melhora a evidência, sem retomar rota ou transformar uma asserção reprovada
  em aprovação. Não foram alterados modelos, sensores, EKF ou watchdogs.

### Resultados observados

| Gate/ensaio | Resultado |
|---|---|
| `make ci-build` | Sete pacotes compilados; snapshot próprio em `artifacts/ci/`, distinto do build local |
| `make ci-static` | 438 casos: 380 dos pacotes + 58 de ferramentas; zero erros/falhas/skips |
| `make ci-mock` | 73 casos principais + cinco de bringup aprovados |
| `make ci-motion-sim` | 22 medições aprovadas, incluindo diagonais e twists combinados; não são 22 casos JUnit adicionais |
| `make ci-simulation`, CPU | 15/19 aprovados: dois circuitos SLAM e duas missões Nav2 reprovados |
| `make ci-simulation`, nativo | 16/19 aprovados: dois circuitos SLAM e missão Nav2 com 20 kg simulados reprovados |
| Após instrumentação final | 438 estáticos e 12 offline aprovados; um caso SLAM isolado aprovado em 361,89 s |

Os cinco casos mock de bringup repetem-se dentro dos dez casos do gate
integrado. Os 12 offline já integram o gate mock. Não somar execuções,
medições, casos repetidos e wrappers como testes distintos. A mudança final
do monitor acrescenta somente log de transição; depois dela foram repetidos
build/estáticos, os 12 offline e o caso SLAM, não o gate integrado inteiro.

Os dois casos de localização (trajetórias e falhas/reinício) passaram nas
duas rodadas integradas. Na rodada CPU, a sequência levou **42,484 s
simulados / 210,36 s de parede**, RTF médio 0,202. No modo nativo, levou
**44,069 s simulados / 110,61 s de parede**, RTF 0,398. Até a execução
nativa excedeu o antigo prazo de 100 s. O novo orçamento não dispensa as
16 medições, covariâncias, frequência, TF único ou limites de parada.

Os logs do Ogre identificaram `llvmpipe` na primeira rodada e
`D3D12 (AMD Radeon (TM) Graphics)` na nativa. A seleção nativa melhorou o
resultado, mas **não resolveu toda a instabilidade**. Nav2 sem carga
completou A→B→A; o cenário de 20 kg simulados perdeu prontidão. Seu resumo
registrou `clock_stalled` e três intervalos de `/clock` acima de 200 ms,
com máximo de 2,34 s de parede. As pausas são evidência de instabilidade
temporal; não provam isoladamente a causa de todas as perdas de saúde.

No SLAM integrado, ambas as tentativas nativas abortaram com
`Localization unhealthy`. O ensaio não tinha, naquele instante, o diagnóstico
complementar no callback: Bool é publicado antes do DiagnosticArray.
Não atribuir esses abortos a uma causa específica sem a evidência faltante.
O logging na origem foi acrescentado para a investigação seguinte.

O último ensaio dirigido executou **somente o primeiro caso parametrizado de
SLAM**, com duas voltas, exportação e reload integral. Passou com erro relativo
XY máximo de 0,0314 m, erro P95 de superfície de 0,0645 m, TF único e células
recarregadas idênticas. Os logs finais mostram apenas falhas de partida antes
de prontidão; não reproduziu a perda durante a rota. Esse aceite isolado
**não apaga as falhas da suíte integrada nem demonstra sua correção**.

A coleta automática da primeira rodada CPU também foi interrompida por
edição do runner durante sua execução, causando erro de leitura Bash depois
dos testes. Os 19 casos JUnit originais foram preservados manualmente antes
de novas execuções. O runner foi validado com `bash -n`; builds/gates seguintes
rodaram com seus arquivos estáveis. Não repetir essa edição durante gates.

### Reprodução e próximo gate

Com as dependências já disponíveis, em ambiente isolado e sequencial:

```bash
make ci-build
make ci-static
make ci-mock
# Somente em host cujo suporte gráfico nativo já foi verificado:
DGBOT_CI_RENDERING=native GALLIUM_DRIVER=d3d12 make ci-simulation
```

`d3d12` é uma seleção local deste WSL, não um padrão para outros hosts.
O próximo gate permanece a **aprovação integrada reproduzível**: capturar
motivo/stamps do monitor, intervalos de `/clock` e prontidão nos circuitos
SLAM e na missão com carga; investigar scheduling/renderização e fluxo de
dados sem ampliar watchdogs ou reduzir sensores. Um teste posterior verde,
por si só, não encerra a investigação das reprovações anteriores. A entrega
não está bloqueada exclusivamente por integrações físicas.

## Prioridade 1 antes da migração — 06/11/2026

Reforço local de CI entregue, sem executar simulação pesada. O bootstrap
delega a um coordenador que captura fontes/versões por tentativa, vincula o
gate ao último build aprovado e mantém o lock da CI durante o teardown do
worker. O gate de movimento possui comando fixo simulado, preflight estrito
compartilhado e lock de domínio mantido até o encerramento de seus processos.
Não foram alterados envelopes, dinâmica ou watchdogs dos nós.

Resultados observados, sobre worktree baseado em `1cc6f6b`:

- `make test-tools`: **95 casos aprovados** (58 anteriores + 37 novos).
  As fixtures usam ferramentas falsas, árvores Git temporárias e processos
  próprios, sem ROS/DDS. Cobrem snapshots, versões, deleções/arquivos novos,
  integridade, overlay ausente/desatualizado, build falho, edição concorrente,
  locks, interrupção/timeout, comando fixo e recusa de XML colcon vazio.
- `make ci-build`: **sete pacotes aprovados**; evidências em
  `artifacts/ci/results/build.rcmzfj25/`.
- `make ci-static`: **475 casos aprovados**, sem erros/falhas/skips, sendo
  **380 dos pacotes + 95 de ferramentas**. Os 95 não são somados novamente.
  XML/logs/snapshot em `artifacts/ci/results/static.vnfldu_4/`; resultado com
  `exit_code=0`, `source_changes=[]` e vínculo ao build acima. A rodada anterior
  `static.hj__z5zs` teve 474 casos, antes do teste adicional de teardown.
- Preflight DDS real, **somente descoberta**, com overlay da CI e domínios
  locais exclusivos 231/232: grafo vazio aceito; nó `_ci_unknown_probe`
  recusado; tentativa de segundo lock recusada. Nenhum backend foi iniciado.
  A primeira consulta no sandbox recusou `EPERM` de socket antes de descobrir
  o grafo; as consultas posteriores usaram permissão de sockets locais, sem
  remover ou contornar essa validação.
- `bash -n scripts/ci.sh scripts/ci_gate.sh scripts/ci_rendering.sh` e
  `git diff --check`: aprovados.

Versões registradas no `packages.tsv` da rodada: `python3-pytest 7.4.4-1`,
`ros-jazzy-rclpy 7.1.12-1noble.20260912.162354` e
`ros-jazzy-ros2launch 0.26.13-1noble.20261006.034901`.

O snapshot do gate contém a revisão adicional da orquestração/testes, com as
mesmas entradas de pacotes do build. Esta atualização documental foi feita
depois de encerrar o gate, não durante ele. Os arquivos históricos na raiz
de `artifacts/ci/` permanecem preservados e não representam esses novos runs.

Não foram reexecutados `ci-motion-sim`, `ci-simulation` ou CI remota nesta
etapa. A prova de integração positiva do wrapper com Gazebo continua para a
máquina de simulação. Permanecem as três reprovações da última rodada integrada
e todos os gates físicos pendentes. A próxima prioridade é ampliar os testes
de falha da missão; ela não está incluída neste aceite de infraestrutura.

## Prioridade 2 antes da migração — 06/11/2026

A suíte offline passou de **12 para 24 casos**, com 12 novos casos de falha
do cliente C++ e sua integração com o gate. Não altera a API v0.9, os nós
C++, watchdogs de produção, perfis simulados, sensores ou hardware.

| Casos novos | Quantidade | Comportamento exigido |
|---|---:|---|
| Meta rejeitada na primeira ou segunda etapa | 2 | `FAULT`, saída sintética zero e nenhuma etapa restante enviada |
| Action `ABORTED` ou `SUCCEEDED` com `error_code != 0` | 2 | Ambos resultam em `FAULT`, sem avançar a rota |
| Servidor ausente na partida | 1 | Pedido recusado; cliente permanece IDLE, sem meta e com saída zero |
| Aceitação depois do prazo da meta | 1 | Cancelar a meta aceita tardiamente; não sair de `FAULT` nem publicar lease ACTIVE |
| Prazo por meta e prazo total da missão | 2 | `FAULT` permanece mesmo com cancelamento recusado, intenção contínua e sucesso tardio |
| Cancelamento recusado e resultado posterior | 1 | Cliente permanece `CANCELLED`; gate zera, mesmo com action ainda executando |
| Prontidão falsa ou gate suspenso | 2 | Cliente entra em `FAULT` e solicita cancelamento; retorno de callbacks não rearma |
| Reinício somente do cliente | 1 | Nova origem de lease/IDLE não permite reset, rearme ou retomada no gate antigo |

Cada caso registra `mission-events.json`: tempos relativos monotônicos,
transições de lease/UUID, pedidos e resultados da action, status de transporte,
cancelamentos, transições zero/não zero da saída e erros da fixture. Os logs
de processos repetidos recebem sufixo numérico, sem sobrescrever o primeiro.
A verificação terminal observa um intervalo com saída zero, não só uma amostra.

O preflight da fixture também exige grafo vazio em modo estrito. A primeira
rodada completa `artifacts/ci/results/mock.kp42_ucg/` foi **reprovada** com
23 erros de setup entre os 85 casos principais: após o primeiro caso de
autonomia, endpoints do ActionServer da própria fixture permaneciam no grafo.
No Jazzy instalado, `Node.destroy_node()` não destrói esse waitable; a fixture
agora chama `ActionServer.destroy()` explicitamente após encerrar o executor.
`ExitStack` assegura liberar os locks próprios também quando o setup falha.
Não foi removida ou contornada a descoberta estrita. Os cinco casos separados
de bringup daquela rodada passaram, sem tornar o gate geral aprovado.

A execução dirigida após a correção aprovou **24/24 casos em 117,27 s**,
sem erros de servidor. Comando conforme o procedimento de teste direto acima,
usando o overlay da CI e `pytest -q -x`; XML e rastros em
`artifacts/priority2-autonomy.Du5eJi/`. Esse ensaio dirigido não é CI remota
nem substitui o resultado do gate mock completo.

Revalidação final, após corrigir a fixture:

- `make ci-build`: sete pacotes aprovados, em
  `artifacts/ci/results/build.qfi0d06r/`.
- `make ci-static`: **475 casos aprovados**, sem erros/falhas/skips, em
  `artifacts/ci/results/static.16yw9kip/` (380 dos pacotes + 95 de ferramentas).
- `make ci-mock`: **84/85 casos principais aprovados**, com uma falha e zero
  erros/skips, em `artifacts/ci/results/mock.cf38e7e5/`. Autonomia aprovou
  **24/24 em 117,71 s**, com 24 rastros e nenhum erro do servidor de fixture.
  Os cinco casos separados de bringup também passaram. Não somar os 24 de
  autonomia novamente aos 85, nem usar esses aceites parciais para aprovar o gate.
- Os três registros de CI acima têm `source_changes=[]`; static/mock vinculam
  explicitamente o build aprovado. Atualizações finais deste relatório foram
  feitas depois de encerrar os gates.

A reprovação remanescente é
`test_industrial_runtime.py::test_robot_profile_refuses_unlocked_commissioning_node`,
fora dos casos novos de missão. O teste recebeu os cinco diagnósticos do
monitor somente leitura, mas o bringup não recusou o grafo: o log registra
início do `controller_manager` e `READY mode=base backend=mock`. Portanto não
foi apenas um encerramento lento após recusa. A fixture encerrou todos os
processos próprios (`all_managed_processes_exited=true`); não houve hardware
ou movimento solicitado nesse ensaio.

Repetição isolada do mesmo caso, com `pytest -q -k
test_robot_profile_refuses_unlocked_commissioning_node`, também **reprovou**
em 16,77 s; XML/logs em `artifacts/priority2-industrial-check.soJRbI/`.
A primeira rodada desta entrega havia aprovado esse caso; ainda não há
causa-raiz estabelecida para a diferença. O `check_graph()` existente já lista
`plc_monitor` entre os nós proibidos. Não foram alterados esse bringup, suas
validações ou os timeouts para obter um resultado verde. Investigar/corrigir
a recusa de grafo ocupado antes de promover o mock geral ou avançar o aceite.

**Atualização posterior em 06/11:** o preflight foi reforçado, mantendo três
segundos de observação e sem chamar serviços industriais. A
[validação da correção](bringup.md#recusa-de-commissioning-reforçada--06112026)
aprovou 504 casos estáticos e 86 mock principais, com os 24 de autonomia
incluídos, além dos cinco de bringup. Os resultados reprovados acima continuam
históricos válidos; não são sobrescritos pela aprovação posterior. A próxima
prioridade de diagnóstico passivo ainda estava pendente naquela revisão;
a entrega posterior está registrada abaixo.

Os prazos menores usados nos casos novos são apenas overrides de fixture
para provocar timeout: por exemplo, meta de 0,6 s com action de 1,2 s, ou
missão de 1,5 s com metas de até 1,2 s. A política versionada permanece em
5 s por meta e 20 s por missão; não são limites físicos. Sintaxe Python,
links/âncoras locais e `git diff --check` também foram verificados.

Na suspensão do gate, o último comando recebido permanece não nulo: o teste
**não** o trata como parada. Verifica a expiração monotônica de prontidão no
cliente, observa o cancelamento na action sintética e somente exige zero novo
depois de retomar o gate. Não há rodas, Nav2 ou driver nessa bancada. Queda
real de servidor/rede, reação do backend e parada física continuam exigindo
gates próprios; os testes de timeout não equivalem a esses aceites.

## Prioridade 3 antes da migração — 06/11/2026

Implementados `timing_recorder` C++ em `dgbot_localization`, evidência aditiva
da decisão do monitor, analisador Python finito e integração aos harnesses
de localização/SLAM/Nav2. O instrumento não publica em ROS, não chama serviços
e não altera validade, EKF, sensores ou watchdogs. Correlação não comprova
causa, prontidão física ou parada. Esquema, limites, uso e cuidados com QoS:
[diagnóstico passivo](localization.md#diagnóstico-passivo-e-correlação-temporal).

Resultados locais observados, sobre worktree baseado em `1cc6f6b`:

| Escopo | Resultado | Evidência |
|---|---|---|
| `make ci-build` final | Sete pacotes aprovados, incluindo gravador e monitor C++ | `artifacts/ci/results/build.j_5x3pfr/` |
| `make ci-static` final | **541 casos**, zero erros/falhas/skips: 424 dos pacotes + 117 de ferramentas | `artifacts/ci/results/static.2x9yvbsw/` |
| `make ci-mock` | **91 casos principais**, zero erros/falhas/skips; autonomia passou nos **29** em 138,424 s | `artifacts/ci/results/mock.o1xpd9dq/` |
| Bringup separado da mesma rodada mock | **Cinco casos aprovados**, cinco de simulação fora da seleção | `mock.o1xpd9dq/bringup.xml` e `bringup.log` |
| DDS dirigido | Seis casos aprovados: cinco novos de captura e o monitor de aquisição já existente, com novas asserções de metadados | `artifacts/priority3-timing.OR7ZNf/timing.xml` |
| Ciclo real do helper, sem backend | Ready, SIGINT, footer, análise e recusa de arquivo existente aprovados | `artifacts/priority3-helper.wK8AWb/` |

Os 15 casos novos de núcleo/arquivo C++ estão dentro dos 424; os 22 novos de
ferramentas estão dentro dos 117. Os 29 de autonomia e 17 industriais estão
dentro dos 91 principais. Não somar casos repetidos ou wrappers CTest.
Build, estático final e mock registram `exit_code=0` e `source_changes=[]`.

A primeira tentativa DDS dirigida `artifacts/priority3-timing.dc5q8J/`
aprovou o monitor, mas falhou ao consultar interfaces por nome antes de o
nome do gravador ter sido descoberto. As assinaturas já estavam pareadas.
A fixture agora aguarda explicitamente o nome/namespace antes da inspeção;
as asserções de **zero publicadores, clientes e serviços** foram mantidas e
passaram. Não foi ampliado ou removido watchdog do robô.

A fixture positiva registra Clock repetido, Clock malformado seguido de
regressão, IMU repetida, Bool true→false e diagnóstico posterior ao Bool.
O analisador preserva esse contexto posterior, época de relógio e idades de
avanço. Os dois limites de captura saem com código 3 e footer
`truncated=true`; modo físico e relógio de timer ROS são recusados com código
2 antes de criar arquivo. O monitor real em fixture comprova que todos os
componentes de um relatório compartilham a decisão e que stamp/count aceitos
continuam coerentes com a IMU congelada.

Depois do mock, a revisão offline acrescentou limite de linha por **bytes**
UTF-8 e recusa de captura antiga **antes** do start do processo. Não alterou
fontes C++ ou interfaces. Foram repetidos `make test-tools` (117 aprovados) e
`make ci-static` (541); a rodada estática anterior `static.8l3sf4r5` teve 539.
As três capturas do mock foram relidas com o analisador final: a positiva
produziu resumo idêntico, e as duas de capacidade permaneceram truncadas.
O mock inteiro não foi repetido após essas duas correções exclusivamente
offline. Os snapshots por tentativa preservam essa diferença de scripts.

O teste real do helper só iniciou o gravador em domínio local exclusivo 231,
sem publicar medições ou iniciar backend. `helper-check.json` conserva
propositalmente `result=FAIL` do exemplo para verificar que a coleta **não**
transforma um gate reprovado em PASS; a verificação externa do helper passou.
O segundo start com o mesmo caminho foi recusado sem outro processo e sem
alterar o arquivo. Não é ensaio de dinâmica ou medição de desempenho.

Não foram executados `ci-motion-sim`, `ci-simulation` ou CI remota nesta
prioridade. A integração dos três harnesses foi preparada e verificada por
sintaxe/contratos/helper, não rodada com Gazebo. As três reprovações integradas
anteriores permanecem: a instrumentação está pronta para a investigação no
host de simulação, mas não demonstrou a causa ou a correção dessas falhas.
Nenhum hardware, mapa físico, firmware ou liberação de tração foi alterado.

## Prioridade 4 antes da migração — 18/11/2026

Implementado `test_ekf_replay` C++: replay determinístico de medidas
hipotéticas em memória, ligado à biblioteca oficial do robot_localization,
sem `rclcpp::init`, nós, DDS, GPU, Gazebo, comandos ou leitura de bags.
Lê máscaras/matrizes de `ekf.yaml` e prazos de `health.yaml` sem alterá-los.
Controle não é configurado na fixture; o perfil simulado conserva
`use_control=true`. Escopo e limites em
[replay numérico](localization.md#replay-sintético-em-memória--pré-nuc).

Os nove movimentos cobrem frente/ré, lateral, giros, diagonais e arco, com
oráculo analítico e tolerâncias declaradas antes da execução. Os demais
casos exercitam repetição, variáveis excluídas, perda individual/total de
medidas, IMU com stamp congelado e avanço steady com relógio ROS hipotético
congelado. `Acquisition` permanece observador independente, não filtro das
entradas do EKF. Não é validação do RosFilter/TF/QoS, dos drivers ou de
replay rosbag. Não publica nem concede qualquer prontidão física.

Resultados locais, sobre `93f55b6` com alterações de trabalho:

| Comando/escopo | Resultado observado |
|---|---|
| `CMAKE_BUILD_PARALLEL_LEVEL=2 make build PACKAGES=dgbot_localization` final | Cinco pacotes compilados, sem instalar dependências |
| `make test PACKAGES=dgbot_localization` | **113 casos novos de XML desta execução**, zero erros/falhas/skips; runtime Gazebo/MAPPING OFF no cache |
| Novo `test_ekf_replay` | **17 casos**, incluídos nos 113; 0,049 s reportados pelo GTest, sem ser benchmark de hardware |
| `make test-tools` repetido após a interrupção | **179 casos aprovados** em 160,63 s; ferramentas falsas, sem runtime ROS/Gazebo |

O resumo global do colcon mostrou 445, incluindo resultados existentes de
outros pacotes e wrappers. **Não** são 445 casos novos: o resumo desta
entrega usa somente os XML de `dgbot_localization/test_results` modificados
depois do marcador da rodada. Os 17 novos não devem ser somados novamente
aos 113. Evidências em `artifacts/priority4/run.nD9hk8/`: `summary.json`,
XML copiados, build/log, versões dpkg, fontes/configurações do ensaio e SHA-256.
São artefatos locais, não uma rodada completa ou remota da CI.

No arco, os erros registrados foram aproximadamente 0,000564 m e
0,000050 rad, abaixo de 0,005 m e 0,01 rad. As propriedades XML arredondam
as métricas a seis casas; zero registrado não significa erro físico nulo.
Os casos de repetição usam diferença de traço < 1e-12 na mesma execução;
não provam reprodução bit a bit entre hosts/compiladores/versões.

Após a interrupção, a integração CMake revelou símbolos indefinidos do
núcleo: o export moderno upstream disponibilizava interfaces ROS, não
`rl_lib`. O teste agora liga explicitamente `robot_localization_LIBRARIES`,
sem fallback, biblioteca copiada ou remoção de verificações. A reprovação
está preservada em `initial-link-failure.log`. A revisão também retirou
uma leitura do buffer de controle sem contrato de inicialização e verificou
estado inicial, matriz inicial e sensor_timeout, sem ampliar tolerâncias.

Versões observadas em 18/11: robot_localization **3.8.4**, rclcpp **28.1.23**
e Eigen **3.4.0**. Diferem do robot_localization 3.8.3 de ensaios históricos;
esses resultados antigos não foram reinterpretados como aprovação do novo
ambiente. O caso é registrado no CTest normal e entrará no próximo
`ci-static`, mas `ci-build`, `ci-static`, `ci-mock` e gates Gazebo completos
**não foram repetidos nesta prioridade**.

O [roteiro de migração](../development/installation.md#migração-do-dgbot-para-o-nuc)
separa instalação, reconstrução limpa, aceite sem runtime, DDS sintético e
simulação no destino. O NUC e suas interfaces não foram acessados; inventário
de CPU/RAM é somente informado pelo responsável. As três reprovações
integradas anteriores e os gates físicos de 13/14/15 continuam pendentes.
Conferência final: `git diff --check`, hashes das cinco entradas arquivadas e
154 links/âncoras locais nos nove documentos revisados aprovados. Configuração
operacional do EKF/health, descrição do robô e código/configuração de safety
não possuem alterações nesta entrega.

## Regressão local antes do NUC — consolidada em 19/11/2026

Regressão **sem Gazebo**, sobre `93f55b6` com alterações locais preservadas.
Primeiro passou o build incremental em `artifacts/ci/results/build.v3rczix2/`.
Para não depender de artefatos compilados antes das atualizações Jazzy,
o aceite final usou overlay novo em `artifacts/ci-nuc.SsKS8X/`, sem apagar
o overlay anterior. Os três gates foram sequenciais e vinculados ao mesmo
build aprovado; não houve instalação de dependências, commit, push ou acesso
ao NUC/hardware físico.

| Gate | Resultado observado | Tentativa sob `artifacts/ci-nuc.SsKS8X/results/` |
|---|---|---|
| `ci-build` do zero, dois workers | Sete pacotes aprovados em 485,723 s | `build.b7v222jw/` |
| `ci-static` | **620 casos**, zero erros/falhas/skips, em 147,079 s | `static.kmdn5yea/` |
| `ci-mock` principal | **91 casos**, zero erros/falhas/skips | `mock.khvs3qvs/xml/` |
| Bringup separado do mesmo gate mock | **Cinco aprovados**, cinco de simulação fora da seleção, em 56,36 s | `mock.khvs3qvs/bringup.xml` |

O gate mock completo levou 438,594 s. Os 179 de ferramentas e 17 do replay
EKF estão **dentro** dos 620 estáticos; os 29 de autonomia e 17 industriais
estão **dentro** dos 91 principais. Não somar os três casos dirigidos do
teste de orquestração novamente nem contar wrappers CTest. A contagem foi
conferida pelos elementos `testcase` dos XML novos, separando bringup.
Nos três resultados finais, `exit_code=0`, `source_changes=[]` e
`physical_release=false`; os hashes de todos os artefatos registrados foram
recalculados e conferidos. As listas dpkg dos gates correspondem à do build.

### Recusa inicial de descoberta e correção do runner

A primeira rodada estática `static.x3u81e4a` aprovou as 179 ferramentas,
mas falhou antes dos testes dos pacotes: o colcon descobriu tanto o pacote
em `src/autonomy/localization` quanto sua cópia arquivada em
`artifacts/priority4/run.nD9hk8/source/`. O runner de testes ainda varria
a raiz, enquanto o build já restringia a descoberta a `src/`.

`ci_gate.sh` agora passa `--base-paths "$ci_repo/src"` também no teste.
Isso mantém todos os pacotes reais e continua recusando duplicatas dentro
de `src/`; não oculta testes, remove validações ou apaga evidências. Três
casos existentes de `scripts/test_ci.py` passaram a criar um manifesto
duplicado no arquivo de evidências e conferir o argumento; passaram no
ensaio dirigido e dentro dos 179 da nova rodada estática. Comandos manuais
da documentação também delimitam `src/` para evitar a mesma ambiguidade.

O reteste `static.r0rm4d2l` encerrou sem `result.json`; seus logs foram
preservados e ele **não foi aceito** como gate concluído. A rodada final
`static.kmdn5yea` foi repetida integralmente. A falha inicial continua no
histórico e não foi reinterpretada como aprovação.

O sandbox recusou sockets locais na conferência preliminar; o `ci-mock`
foi executado com permissão explícita para DDS local e fixtures TCP em
loopback. Não houve redirecionamento para CLP ou dispositivo. A seleção
permaneceu mock/sintética e preservou preflights e locks.

Versões do ambiente: robot_localization 3.8.4, rclcpp 28.1.23,
ros2_control 4.50.0, mecanum_drive_controller 4.43.1 e libmodbus 3.1.10.
O snapshot de fontes de `mock.khvs3qvs/sources.tar.gz` contém as alterações
locais e a correção do runner; seu manifest e resultados ficam ao lado.
É fonte para reconstrução, **não** um overlay binário para copiar ao NUC.
O arquivo precede esta atualização documental de fechamento.

Resultado: regressão local sem Gazebo aprovada para esta preparação de
transferência. **Não** é execução remota de GitHub Actions, teste no NUC,
aceite físico ou fechamento da Sprint 15. As três reprovações do gate
integrado daquela rodada foram reavaliadas no NUC em 27/11.

## Regressão integrada no NUC

Em **27/11/2026**, no NUC11TNHi7 com Ubuntu 24.04.5, ROS 2 Jazzy e Gazebo
Harmonic, `DGBOT_CI_RENDERING=native make ci-simulation` aprovou **19 casos,
zero erros, falhas ou skips**, em 11 min 55 s na contagem do colcon. Os XML
registram dois casos de localização, três de mapeamento, quatro de navegação
e dez de bringup. O aviso de `stderr` dos quatro demais pacotes corresponde
a `No tests were found` para o filtro deste gate.

Evidências em `artifacts/ci-nuc-20261126/results/simulation.e9ohc4id/`,
vinculadas ao `ci-build` incremental `build.2hp_iz04/`, que aprovou sete
pacotes. O snapshot tem base `348ab3d` com três arquivos modificados:
o teste de TF republica as duas autoridades sintéticas até o observador
detectá-las, `mission_runner` republica o estado terminal durante o segundo
de espera já existente e o teste Nav2 standalone pede o desligamento ao
lifecycle manager antes de sinalizar o launch. O registro final contém
`exit_code=0`, `source_changes=[]` e `physical_release=false`. Os hashes
dos 802 artefatos registrados foram conferidos. Versões do ensaio:
`robot_localization` 3.8.4, SLAM Toolbox 2.8.5, Nav2 Collision Monitor 1.3.14
e `gz_ros2_control` 1.2.20.

Os dois circuitos SLAM passaram com exportação e recarga do mapa, e a missão
A → B → A passou com 0 e 20 kg simulados. Os três ensaios standalone que
iniciam Nav2 registraram `nav2_lifecycle_shutdown=true`; o caso de bringup
de navegação registrou encerramento coordenado. O SLAM Toolbox encerrou
normalmente nos dois circuitos e no bringup de SLAM. Os logs desta rodada
registram algumas saídas `-2` durante o `SIGINT` do teardown e nenhuma
recorrência observada de `SIGSEGV` ou `SIGABRT`.

No mesmo NUC, as rodadas anteriores já haviam aprovado `ci-static` (620
casos em `static.fugytsx5/`) e `ci-motion-sim` (`motion-sim.di06927t/`).
O `ci-mock` anterior do NUC (`mock.h75nc6wq/`) registrou quatro falhas entre
91 casos principais: duas em testes industriais sintéticos e duas na
autonomia offline. Os cinco casos de bringup da seleção mock passaram. Os
gates físicos de 13/14/15 continuam pendentes.

### Revalidação dirigida do mock no NUC

No reteste de 27/11/2026, as quatro falhas originais passaram isoladamente.
Em rodadas seguintes, os preflights industriais ainda aceitaram de forma
intermitente o grafo com monitor sintético ou publisher de movimento. Isso
também ocorreu com domínios fora da faixa efêmera do Linux. Exemplos em
`mock-focus-after.dlnQ8F/` e `mock-focus-verified.SFCidm/`, sob
`artifacts/ci-nuc-20261126/results/`.

Em `mock-focus-verified.SFCidm/`, o preflight do caso com monitor renomeado
declarou o grafo livre e iniciou a base mock indevidamente. O teste reprovou
e enviou `SIGINT` durante a inicialização. `robot_state_publisher` e
`ros2_control_node` abortaram com `SIGABRT` ao tentar criar, respectivamente,
uma assinatura e um publisher depois de o contexto ROS ser invalidado. Os
PIDs do `robot_profile.log` coincidem com os relatórios do Apport. No reteste
`mock-affected-suites.EePY4U/`, esse caso recusou o grafo antes de iniciar
os processos da base.

O preflight de commissioning passou a confirmar o domínio e os sockets
locais, além de consultar o pareamento passivo de `/cmd_vel/safe` durante a
mesma janela de três segundos. A fixture industrial usa Fast DDS com
anúncios de descoberta a cada 250 ms. Essa configuração fica no teste.
Os três casos de recusa, contando as duas variantes do monitor, passaram
em cinco rodadas consecutivas com o perfil de diagnóstico em
`mock-dds-discovery.ldIApM/`. O resultado mostra o efeito do perfil no ensaio.
A causa da perda de descoberta com a configuração anterior segue incerta.
[Configuração de descoberta do Fast DDS](https://fast-dds.docs.eprosima.com/en/2.14.x/fastdds/xml_configuration/domainparticipant.html).

A fixture de autonomia espera o pareamento do publisher de intenção antes
de iniciar a missão. No caso de aborto ou código de erro, o servidor só
libera o resultado depois de o teste observar intenção aprovada. Os prazos
do guard e as asserções de parada, motivo da falha e avanço de rota foram
preservados.

Com as mudanças finais, `ci-build` aprovou sete pacotes em `build.9_h938j8/`.
O reteste em `mock-affected-suites.EePY4U/` aprovou **38 casos industriais**
(21 estáticos e 17 de runtime) e **seis casos dirigidos de autonomia**.

### Gate mock completo no NUC

Em **27/11/2026**, `make ci-mock` aprovou **91 casos principais e cinco
casos de bringup** no NUC. Os cinco casos de simulação de bringup ficaram fora
da seleção mock. O colcon levou 5 min 15 s, a seleção separada de bringup
levou 40,29 s e o runner registrou cerca de 5 min 58 s no total.

A tentativa `artifacts/ci-nuc-20261126/results/mock.57rdw9o1/` está vinculada
ao build `build.9_h938j8/` e registrou `exit_code=0`, `source_changes=[]`
e `physical_release=false`. A conferência dos XML e dos 538 hashes do
registro foi aprovada. As mensagens de `stderr` de `dgbot_bringup`,
`dgbot_description` e `dgbot_localization` informam que o filtro CTest dessa
etapa não selecionou casos desses pacotes. O bringup foi validado na etapa
separada. Os logs e relatórios de crash não registraram novos abortos na rodada.

### Gate estático no mesmo build

Em **27/11/2026**, `make ci-static` aprovou **620 casos**, sem erros, falhas
ou skips, no mesmo build `build.9_h938j8/` usado pelo `ci-mock` aprovado.
O colcon registrou 18,4 s e o runner completo, 49,94 s. Em
`artifacts/ci-nuc-20261126/results/static.6rzcgjk_/`, os 35 XMLs e os
84 hashes registrados foram conferidos. O resultado contém `exit_code=0`,
`source_changes=[]` e `physical_release=false`.

## Pendências para encerrar a sprint

- fechar gates físicos de 13/14, a matriz física de 15A, supervisor/permissivos,
  proveniência dos dados brutos e tolerâncias/carga/área;
- estender replay/exportação explicitamente, com dados físicos aprovados e
  allowlist própria. O replay atual da Sprint 14 continua apenas sintético de
  sensores; leases/comandos/prontidão não serão reproduzidos como estado vivo;
- implementar e validar perfis físicos de EKF, mapeamento, AMCL e Nav2;
  nenhuma recusa `*_real` equivale a um desses perfis;
- executar 15C–15G e medir mapa, localização, geometria, trajetórias, paradas
  e recuperação com referência externa e responsáveis pelo ensaio;
- executar CI remota quando autorizada; os ensaios relatados são locais,
  não comissionamento nem homologação de hardware.

O `nav2_sim.yaml`, os guards sim-only, URDF/XACRO/malhas e mapas aprovados
existentes não foram alterados. Não houve instalação automática de pacotes.
