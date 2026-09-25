# Validação da Localização e do EKF

Este roteiro valida a Sprint 7 somente em simulação. Ele não autoriza movimento
do AMR físico. O gate automatizado usa o Gazebo real e o EKF oficial, sem
interfaces gráficas. Os testes manuais permanecem disponíveis para inspeção.

Resultado da execução: [relatório de 17/09/2026](sprint7-report.md).

## Gate automatizado completo

Depois de compilar os quatro pacotes:

```bash
build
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
