# Validação da Localização e do EKF

## Diagnóstico passivo e correlação temporal

Instrumentação da prioridade 3, separada do aceite de dinâmica. Não inicia
Gazebo, drivers, EKF ou movimento e não altera os watchdogs. Para anexar o
gravador a um ensaio simulado **já autorizado e isolado**, com domínio local
explicitamente definido pelo operador:

```bash
make ci-build
source /opt/ros/jazzy/setup.bash
source artifacts/ci/install/setup.bash
: "${ROS_DOMAIN_ID:?Informe o mesmo domínio do ensaio simulado}"
export ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST
unset ROS_LOCALHOST_ONLY
mkdir -p artifacts/timing
ros2 run dgbot_localization timing_recorder --ros-args \
  -p source_mode:=sim -p duration_s:=120.0 \
  -p output_file:="$PWD/artifacts/timing/execucao-nova.jsonl"
# Depois de encerrar o gravador; usar um nome novo a cada execução:
python3 scripts/analyze_timing.py artifacts/timing/execucao-nova.jsonl \
  --output artifacts/timing/execucao-nova-summary.json
```

Ctrl+C fecha o arquivo com `reason=observer_stopped`; prazo vencido usa
`duration_elapsed`. Encerrar a captura não solicita parada do robô. Arquivo
existente, symlink final, modo físico e `use_sim_time=true` são recusados.
O observador não toma o lock de perfil: ele não é outra composição do robô;
as fixtures que publicam dados e os backends continuam exigindo isolamento.
`source_mode` é rótulo de configuração, não autenticação de um equipamento.

Parâmetros: `source_mode=sim|fixture`, `output_file` obrigatório,
`duration_s` de 0,05 a 1800 (padrão 1800), `max_records` de 32 a 2.000.000
(padrão 1.000.000) e `max_bytes` de 16 KiB a 256 MiB (padrão 64 MiB).
Os registros de início/assinaturas/footer também usam esse orçamento. Há
reserva para footer de limite, `truncated=true`, e saída de processo **3**;
não há sobrescrita ou crescimento ilimitado. Falha de IO/validação sai **2**;
SIGKILL/queda pode deixar arquivo sem footer, que o analisador marca incompleto.

| Registro JSONL v1 | Interpretação |
|---|---|
| `start`, `subscription`, `observer_ready` | Modo, limites, origens steady/system e nomes efetivamente resolvidos dos tópicos; `physical_release=false` |
| `sample` | Stamp em ns ou null se malformado, gap de callback, delta de stamp, idade desde avanço e contadores de repetição/regressão/malformados; zero não comprova aquisição aceita |
| `diagnostic` | Componente, nível, motivo, stamp do relatório e lista de KeyValue, preservando duplicatas; campos de decisão do monitor permanecem na origem |
| `readiness` | Valor Bool e chegada, com `headerless=true` e `retained_possible=true`; não confirma horário da decisão ou parada |
| `tick` | Gap do próprio timer e idades de chegada/avanço do relógio, mesmo sem callbacks de `/clock` |
| `end` | Motivo, flag de limite e quantidade de registros anteriores; sua presença não aprova saúde ou dinâmica |

Eventos têm sequência de arquivo, `arrival_steady_ns`, `arrival_system_ns`,
último `/clock` observado (`clock_ns`, null se ausente/inválido) e
`clock_epoch`, incrementado em regressão. Zero é diferente de relógio ausente.
`stamp_age_ns` compara somente com o último `/clock` recebido pelo observador;
valor negativo não basta para condenar um produtor como futuro. Não subtrair
steady de máquinas diferentes para inferir latência; relógio system pode
sofrer ajuste independente. Reinício do monitor reinicia sua sequência e
muda `monitor_start_steady_ns`, não o relógio do gravador.

Tópicos padrão: `/clock`, `/odom/raw`, `/imu/data`, `/odometry/filtered`,
`/scan/slam`, `/tf`, `/diagnostics`, `/system/diagnostics` e os três Bools de
prontidão. Cada assinatura aceita `<stream>_topic` imutável; as linhas
`subscription` documentam o nome final. TFs só incluem `odom→base_footprint`
e `map→odom`, configuráveis por `odom_frame`, `base_frame` e `map_frame`.
Não grava imagens, ranges completos, poses ou comandos. Medições/diagnósticos
usam QoS best-effort/volatile; Bools usam reliable/transient-local. Não garante
capturar todos os pacotes, e ausência no arquivo não prova ausência no produtor.

Lotes TF/diagnóstico e strings têm limites, com omissões marcadas, inclusive
`input_truncated`, `values_omitted` e `text_truncated`. O analisador é finito
(arquivo até 256 MiB, linha até 64 KiB), janela de 0 a 2 s (padrão 0,5 s),
até 64 perdas de prontidão e até 128 diagnósticos por contexto. Limites de
arquivo/correlação, omissões ou footer ausente não viram aprovação silenciosa;
CLI sai 3 para captura/análise parcial. `window_complete=false` avisa quando
o fim da captura não cobriu a janela posterior. A saída é correlação, não
veredicto de causa ou autorização operacional.

Os harnesses simulados geram automaticamente `timing.jsonl` e
`timing-summary.json`, após o preflight e antes de lançar o backend. O
gravador é encerrado por último. Uma falha de captura fica em `timing_capture`
sem apagar a asserção original ou retomar a rota. A instrumentação dos
harnesses será exercitada no host de simulação; esta entrega não executa
novamente os gates Gazebo nem aprova suas reprovações anteriores.

## Replay sintético em memória — pré-NUC

`test_ekf_replay` roda a biblioteca C++ oficial, não um EKF reimplementado.
É registrado no CTest normal com `BUILD_TESTING=ON` e no `ci-static`, sem
opt-in de runtime. Não exige Gazebo, GPU, socket DDS ou processo ROS. Na
compilação local padrão, com gates de runtime desligados:

```bash
make build PACKAGES=dgbot_localization
make test PACKAGES=dgbot_localization
```

Para a regressão ampla, usar `make ci-build` antes de `make ci-static`.
O JUnit/GTest preserva cada caso e propriedades `scope`,
`physical_release=false`, controle desabilitado na fixture e versão da
biblioteca. Não somar wrappers CTest aos casos. Os YAMLs operacionais são
lidos pelo parser de parâmetros do rclcpp, sem mudar seus valores; os
caminhos compilados exigem reconstruir o workspace em outra máquina.

Critérios definidos para esta bancada numérica, **não tolerâncias físicas**:

| Verificação | Entrada e critério |
|---|---|
| Translação/rotação | 9 casos: frente/ré, esquerda/direita, dois giros, duas diagonais e arco; até 0,1 m/s por eixo e 0,25 rad/s, dois segundos sintéticos |
| Oráculo | Solução analítica de velocidade corporal constante; erro planar < 0,005 m, yaw até 0,01 rad e velocidades até 0,005 nas unidades correspondentes |
| Amostras | 101 instantes a 50 Hz; rodas e IMU por instante, 202 atualizações; nenhum sleep ou tempo de parede do host |
| Covariâncias | Estado/matriz finitos, assimetria < 1e-10 e autovalor mínimo >= -1e-10 nos cenários verificados |
| Repetição | Mesma sequência interna duas vezes; diferença de traço < 1e-12, não promessa de identidade bit a bit entre CPUs/versões |
| Variáveis excluídas | Pose/yaw e yaw rate falsos das rodas, yaw absoluto e aceleração falsos da IMU não alteram o traço selecionado |
| Perdas | Dropout individual e total deixam aquisição inválida mesmo com estimativa disponível; incertezas não observadas crescem |
| Stamp congelado | IMU repetida não aumenta contagem aceita; rodas continuam e dado novo pode recuperar aquisição, sem armar nada |
| Relógio congelado | Sem novos dados/tempo ROS, o avanço steady hipotético além do prazo de health produz arrival_timeout |

Variâncias de medidas são hipóteses sintéticas: rodas vx=0,02 e vy=0,08,
IMU wz=0,001; restrições planares usam variância 1e-6. Não são calibração
da D455 ou dos encoders. Process noise, matriz inicial e máscaras vêm do
YAML atual. Controle preditivo não é configurado na fixture; o perfil
simulado continua com `use_control=true`, sem alteração.

A implementação usa headers e biblioteca instalados; referências:
[API Ekf upstream](https://github.com/cra-ros-pkg/robot_localization/blob/3.8.4/include/robot_localization/ekf.hpp)
e [RosFilter upstream](https://github.com/cra-ros-pkg/robot_localization/blob/3.8.4/src/ros_filter.cpp).
A biblioteca é BSD-3-Clause; a fixture é código próprio, sem copiar o
algoritmo. O pré-processamento planar numérico não substitui o RosFilter:
não valida TF, QoS, fila de callbacks, conteúdo de mensagens ROS, replay de
bag, reset automático ou integração com safety. Monitor e EKF permanecem
independentes; o watchdog não vira um filtro de medidas do EKF.

Aceite local de 18/11/2026: 17 casos do replay aprovados, incluídos nos
113 casos novos do pacote; 179 testes de ferramentas aprovados separadamente.
Versões, artefatos, falha de link inicial e exclusões da contagem:
[relatório da prioridade 4](autonomy.md#prioridade-4-antes-da-migração--18112026).

## Contexto dos gates de dinâmica

Este roteiro valida a Sprint 7 somente em simulação. Ele não autoriza movimento
do AMR físico. O gate automatizado usa o Gazebo real e o EKF oficial, sem
interfaces gráficas. Os testes manuais permanecem disponíveis para inspeção.

Resultado da execução: [relatório de 17/09/2026](sprint7-report.md).
Revalidação de 03/11/2026: os dois casos de localização passaram após separar
tempo simulado e de parede no harness. Isso não aprova os demais gates de
SLAM/Nav2; situação atual na [consolidação de autonomia](autonomy.md#revalidação-local--consolidada-em-06112026).

## Gate automatizado completo

O caminho preferido executa localização junto dos demais gates simulados,
em overlay de CI separado e sem instalar dependências implicitamente:

```bash
make ci-build
make ci-static
make ci-mock
make ci-simulation
```

Para selecionar somente localização, após compilar/carregar o overlay local:

```bash
make build PACKAGES=dgbot_localization
source /opt/ros/jazzy/setup.bash
source install/setup.bash
python3 -m pytest -q -s \
  src/autonomy/localization/validation/test_localization_runtime.py
```

O runner escolhe domínio DDS e partição Gazebo próprios, usa tópicos internos
de teste para injetar falhas e encerra somente os processos que criou. Não
conecta ao robô físico nem interfere em outro launch aberto. Os logs e o
`summary.json` são escritos no diretório temporário mostrado ao final. Para
preservá-los em uma pasta escolhida:

```bash
DGBOT_VALIDATION_DIR="$PWD/log/validation/sprint7_novo_ensaio" \
  python3 -m pytest -q -s \
  src/autonomy/localization/validation/test_localization_runtime.py
```

Os testes de simulação ficam fora da suíte estrutural padrão. É possível
registrá-los explicitamente no CTest:

```bash
colcon build --symlink-install --packages-select dgbot_localization \
  --cmake-args -DDGBOT_ENABLE_SIM_TESTS=ON
colcon test --packages-select dgbot_localization
colcon test-result --verbose
```

Use `-DDGBOT_ENABLE_SIM_TESTS=OFF` no próximo build para voltar ao gate leve.
Execução automatizada requer sockets DDS/Gazebo e acesso ao renderizador dos
sensores. Falha de ambiente não equivale a um teste de dinâmica aprovado.

Trajetórias e falhas/reinício são dois testes independentes. Uma reprovação
da dinâmica não impede a execução dos testes de falha. O resumo preserva
`result: FAIL` enquanto qualquer um dos gates não estiver aprovado.

Para repetir todos os gates com uma carga simulada de `20 kg`, sem alterar
o launch ou as tolerâncias:

```bash
DGBOT_VALIDATION_PAYLOAD_KG=20.0 \
  DGBOT_VALIDATION_DIR="$PWD/log/validation/sprint7_payload20_novo_ensaio" \
  python3 -m pytest -q -s \
  src/autonomy/localization/validation/test_localization_runtime.py
```

A variável aceita massa não negativa e finita; o padrão é `0 kg`. O ensaio
não declara capacidade de carga do chassi nem torque disponível no AMR real.

### Critérios definidos antes dos ensaios

| Métrica | Limite |
|---|---:|
| Casos | frente, ré, esquerda, direita, duas rotações, duas diagonais; duas repetições |
| Excitação | `0,10 m/s` por eixo; `0,25 rad/s`; duração `1 s` |
| Erro de deslocamento primário | `0,03 m` ou `0,08 rad` |
| Acoplamento fora do eixo | `0,04 m`; `0,08 rad` |
| Pose relativa EKF contra Gazebo | `0,04 m`; `0,08 rad` por caso |
| RMSE de velocidades EKF contra Gazebo | `0,03 m/s` em X/Y; `0,04 rad/s` em yaw |
| Parada após comando zero | `0,50 s` |
| Parada física após perder comandos | `0,65 s`, incluindo timeout de referência `0,50 s` |
| Repetibilidade | `0,02 m`; `0,04 rad` |
| Frequência EKF em tempo simulado | `27–33 Hz` |
| Autoridades de `odom -> base_footprint` | exatamente uma; diagnóstico rejeita uma segunda |
| Covariâncias de saída | finitas, simétricas e semidefinidas positivas |
| Reinício do EKF com pose restaurada | salto máximo `0,02 m` e `0,02 rad` |
| Continuidade incluindo falhas/recuperação | passo máximo `0,05 m` e `0,05 rad` entre saídas |

O gate também verifica IMU ou odometria ausentes na partida, interrupção de IMU/odometria,
atraso de `600 ms` em cada entrada, frame/covariância inválidos, recuperação,
perda completa de sensores e reinício controlado do EKF. As variâncias das
velocidades sem correção devem aumentar durante perda de entrada. Ground
truth é observação: nunca entra no EKF.

Cada movimento começa após `1,5 s` de estabilização. O comando inicial e o
relógio de medição começam juntos. A condição de parada considera velocidades
filtradas, juntas e ground truth: rodas paradas não provam que o chassi deixou
de se mover. Esses cuidados não alteram as tolerâncias.

### Orçamento de execução e relógios

O validador mede durações, erro e parada em **tempo simulado**. O antigo
timeout de 100 s de parede da orquestração podia interromper uma execução
válida em hosts que renderizam abaixo do tempo real: somente estabilização
e excitação exigem `16 × (1,5 + 1,0) = 40 s` simulados.

O harness agora deriva um orçamento de `52,4 s` simulados do perfil existente:
16 casos vezes estabilização, excitação, parada máxima e três transições de
timer a 20 Hz, mais 2 s de margem inicial/final. Mantém ainda teto absoluto
de **240 s de parede** para a sequência e falha se o relógio não avançar por
**10 s de parede**, regredir ou for inválido. O CTest reserva 420 s para os
dois casos, partida e teardown. Nenhum desses orçamentos muda os watchdogs
do robô, as tolerâncias da tabela ou a exigência de 16 medições aprovadas.

`summary.json` registra duração em ambos os relógios e fator de tempo real
observado. Essa razão mede desempenho do ensaio, não precisão física.
O núcleo de tempo possui testes sem ROS, incluindo progresso a 0,3×,
congelamento/regressão e expiração dos limites simulado e absoluto.

## 1. Build e launch

Na raiz `~/dgbot-v2`:

```bash
build
ros2 launch dgbot_localization localization_sim.launch.py
```

O launch abre o chão de fábrica, sensores, Gazebo, RViz, o bridge de ground
truth e um único `ekf_filter_node`. O RViz mostra:

- laranja: `/odom/raw`;
- verde: `/odometry/filtered`.

O display completo de TF permanece desligado por padrão para reduzir ruído
visual. Ative `TF Authority` temporariamente no
painel `Displays` somente quando precisar inspecionar a árvore.

O ground truth fica disponível para medição no tópico, mas não é desenhado no
RViz porque nasce no frame `world`, enquanto a tela usa `odom`. O EKF nasce na
origem de `odom`; compare deslocamentos relativos a cada pose inicial, não as
coordenadas absolutas.

## 2. Contrato mínimo

Em outro terminal, após `source install/setup.bash`:

```bash
ros2 param get /mecanum_drive_controller enable_odom_tf
ros2 param get /ekf_filter_node publish_tf
ros2 param get /ekf_filter_node base_link_frame
ros2 topic echo /odometry/filtered --once --field header
ros2 topic hz --use-sim-time /odometry/filtered
ros2 run tf2_ros tf2_echo odom base_footprint
ros2 topic echo /diagnostics --once
ros2 topic echo /localization/healthy --once
```

Aceite:

- controlador retorna `Boolean value is: False`;
- EKF retorna `Boolean value is: True` para `publish_tf`;
- `base_link_frame` é `base_footprint`;
- saída usa `frame_id: odom` e `child_frame_id: base_footprint`;
- taxa estabiliza entre 27 e 33 Hz;
- TF é contínuo, sem `NaN`, saltos periódicos ou disputa visível;
- diagnóstico não apresenta erro de configuração ou transformação.
- `/localization/healthy` retorna `data: true` com todos os fluxos válidos.

Confirme também as entradas:

```bash
ros2 topic hz /odom/raw
ros2 topic hz /imu/data
ros2 topic echo /imu/data --once --field angular_velocity_covariance
```

A covariância do giroscópio Z não deve ser negativa. Valor zero será tratado
como falha do bridge a corrigir antes de aprovar a Sprint para o hardware.

## 3. Movimentos de ensaio

Publique apenas na simulação iniciada com
`localization_sim.launch.py allow_test_source:=true`, interrompendo cada
comando com `Ctrl+C`. Esse argumento é exclusivo de ensaio. Depois de
interromper, os watchdogs do safety e do controlador devem zerar o movimento.

Avanço:

```bash
ros2 topic pub --use-sim-time -r 10 /cmd_vel/test geometry_msgs/msg/TwistStamped \
  "{header: {stamp: now, frame_id: base_footprint}, twist: {linear: {x: 0.20}}}"
```

Lateral:

```bash
ros2 topic pub --use-sim-time -r 10 /cmd_vel/test geometry_msgs/msg/TwistStamped \
  "{header: {stamp: now, frame_id: base_footprint}, twist: {linear: {y: 0.15}}}"
```

Rotação:

```bash
ros2 topic pub --use-sim-time -r 10 /cmd_vel/test geometry_msgs/msg/TwistStamped \
  "{header: {stamp: now, frame_id: base_footprint}, twist: {angular: {z: 0.30}}}"
```

Em cada movimento confirme:

- a trajetória verde permanece contínua;
- o sinal de `x`, `y` ou yaw corresponde ao comando;
- a diferença para o ground truth cresce de forma gradual, não em saltos;
- depois do timeout, velocidades filtradas convergem para próximo de zero.

As métricas formais de erro usam deltas com origem removida:

```text
erro(t) = [pose(t) - pose(t0)]EKF - [pose(t) - pose(t0)]ground_truth
```

Os limites quantitativos são os do gate acima, baseados no perfil de baixa
energia da Sprint 5. Eles não são uma calibração para carga ou hardware real.

## 4. Sensor ausente, atraso e reinício

O launch permite trocar os tópicos sem editar YAML.

IMU ausente:

```bash
ros2 launch dgbot_localization localization_sim.launch.py \
  imu_topic:=/test/missing_imu
```

O filtro deve continuar publicando translação baseada em rodas. O monitor
independente publica `/localization/healthy: false` e diagnóstico da entrada
ausente. Sem IMU, yaw não é corrigido: não continue uma missão nesse estado.

Odometria ausente:

```bash
ros2 launch dgbot_localization localization_sim.launch.py \
  odometry_topic:=/test/missing_odom
```

O filtro recebe apenas `wz`: posição não deve inventar deslocamento. Esse modo
serve para observação da falha, não para continuar uma missão.

O EKF usa `sensor_timeout=0,2 s`. O monitor exige mensagens recentes
(`max_message_age=0,3 s` em tempo ROS e `max_wall_age=1,0 s` no computador).
O runner injeta `600 ms` de atraso sem interromper a chegada das mensagens,
demonstrando que frequência de chegada não substitui validade do timestamp.

### Reinício do EKF sem reiniciar o mundo

O EKF não tem respawn automático. Reiniciá-lo com origem zero durante uma
missão causaria um salto no TF. O gate para o robô, interrompe as entradas de
teste, guarda a última pose/covariância, reinicia o nó, restaura a pose pelo
serviço `/set_pose` e só então libera as entradas. A preservação dessa origem
é comprovada pelo limite de `0,02 m` / `0,02 rad`.

Em uma execução completamente nova do Gazebo, uma nova origem `odom` é
intencional. A futura orquestração de bringup/safety deverá distinguir essas
duas situações; não habilite respawn silencioso do EKF.

Para reinício, encerre o launch com `Ctrl+C`, verifique que não restaram nós e
execute-o novamente:

```bash
ros2 node list
ros2 launch dgbot_localization localization_sim.launch.py
```

Não devem existir nós duplicados, loop de TF ou salto contínuo após a nova
origem ser estabelecida.

### O que este monitor não faz

`localization/healthy` e `/diagnostics` tornam a perda de observabilidade
explícita. O EKF pode continuar extrapolando velocidade e pose sem sensores.
O monitor não corta comandos e não é E-stop; seu estado alimenta o gate do
Nav2, enquanto `dgbot_safety` mantém a autoridade final.
No ensaio de perda completa, a parada do modelo físico ocorre pelo timeout
independente do controlador quando o runner também deixa de enviar comandos.
Se outro produtor continuar enviando comandos, este monitor sozinho não o
impedirá. Nav2/safety deverão consumir a saúde da localização e inibir missão
nesse estado.

### Desempenho gráfico

O operador observou RTF médio de aproximadamente `74%` com Gazebo GUI e RViz
juntos; isolou o custo nas interfaces. Conforme decisão do projeto, ambos
continuam habilitados por padrão. É um alerta, não motivo para reduzir a
frequência do EKF. O gate automatizado usa servidor sem janelas.

## 5. Retorno enxuto para análise

Envie somente:

1. erros/warnings relevantes do launch;
2. os dois valores de `enable_odom_tf` e `publish_tf`;
3. taxa média de `/odometry/filtered`;
4. header de uma mensagem filtrada;
5. covariância angular da IMU;
6. comportamento visual em avanço, lateral e rotação.
