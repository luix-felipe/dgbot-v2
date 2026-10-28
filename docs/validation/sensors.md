# Sensores físicos e instrumentação offline — Sprint 14

## Estado e limites

Em 28/10/2026, o responsável informou **OLEI LR-1BS5H e RealSense D455**,
com detalhes a confirmar. O [inventário de 14A](sensors-inventory.yaml) registra
o que falta; não contém endereços, seriais, aprovação de torque ou calibração.
IMU integrada da D455 continua candidata, não seleção validada.

A entrega de software implementa **parte de 14B**: monitor C++ passivo,
política sintética, preflight, fixtures e replay restrito. Não implementa
parser/protocolo OLEI, driver físico, composição RealSense, extrínsecas reais,
gravação de bancada física ou aceite 14C–14F. Não instala SDKs/drivers e não
abre USB/Ethernet do AMR. A Sprint 14 não está concluída.

`dgbot_bringup/real_sensors.launch.py` recusa execução antes de iniciar nós.
O Makefile conserva `real-sensors`, `real` e `hybrid` bloqueados. Não remover
esses gates para experimentar o hardware ou usar a fixture como substituto.

## Instrumentação de 14B

`sensors_health_monitor` é C++, com validação separada em `health.hpp/.cpp`.
Aceita apenas calibração `synthetic-v1` e modos:

| Modo | Prefixo | Relógio ROS | Origem |
|---|---|---|---|
| `fixture` | `/sensors/offline` | Sistema | Publicadores de teste identificados |
| `replay` | `/sensors/replay` | `/clock` do player | Bag sintético com manifest e hashes |

Os quatro streams medidos são `scan`, `imu/data`, RGB e depth nativo. Os dois
CameraInfo são independentes: depth não usa intrínsecas de cor. A árvore
estática usa somente `fixture_*`, não os frames/calibrações do robô. Não há
URDF duplicado, TF de rodas, `map`, `odom`, EKF ou nuvem corrigida do Gazebo.

Verificações atuais:

- início inválido; duas medidas válidas e avançando para observar taxa;
- stamp de aquisição não nulo, idade, futuro/regressão/repetição, janela dos
  raios do scan, interrupção e timeout em relógio monotônico;
- scan com geometria/timing/tamanho coerentes, cobertura e valores REP-117;
  NaN não é convertido em `+Inf` ou espaço livre;
- IMU com vetores/covariâncias válidos; covariância zero é desconhecida, não
  certeza. Orientação indisponível usa `orientation_covariance[0]=-1`;
- imagens com encoding, dimensões, stride, endian e tamanho consistentes;
  depth `16UC1` em mm ou `32FC1` em m, com cobertura mínima de profundidade;
- CameraInfo calibrado e compatível com o perfil; stamp antigo de calibração
  persistente não expira por si só. Mudança de perfil/intrínsecas exige reinício;
- TF estático completo, finito, sem alteração ou autoridades concorrentes;
- publicadores distintos de um mesmo stream/calibração invalidam a sessão;
- política somente leitura durante a sessão, inclusive modo de relógio.

As tolerâncias em `config/offline_health.yaml`, resolução **8×4** e scan com
**9 raios** são deliberadamente sintéticos. Não são perfis de captura OLEI/D455
nem tolerâncias físicas aprovadas. A taxa reportada é o inverso do último
intervalo entre medidas aceitas, não estatística P95/P99. Os contadores de
recebidos/rejeitados não medem perda de pacotes de um protocolo ainda desconhecido.

`status` publica sete componentes a 10 Hz de parede; `health` consulta o mesmo
estado. `physical_release=false` aparece mesmo quando todos estão utilizáveis.
Nenhum publisher de comandos/prontidão do robô ou cliente de armamento existe.
Essa instrumentação não confirma identidade de hardware, ligação física,
sincronização entre dispositivos nem segurança certificada.

## Execução local

```bash
make build PACKAGES=dgbot_sensors
make test PACKAGES=dgbot_sensors
make test-tools
```

Para abrir apenas o monitor passivo, em domínio DDS exclusivo e sem outros
perfis de robô/sensores:

```bash
ROS_DOMAIN_ID=191 make sensors-offline
```

O atalho restringe descoberta a `LOCALHOST`; não inicia publicador de fixture.
É esperado ficar inválido na ausência de dados. Para consulta, em outro terminal:

```bash
source /opt/ros/jazzy/setup.bash
source install/setup.bash
export ROS_DOMAIN_ID=191
export ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST
ros2 service call /sensors/offline/health std_srvs/srv/Trigger '{}'
ros2 topic echo /sensors/offline/status
```

O preflight exige domínio explícito, socket local funcional, lock compartilhado
com bringup/commissioning e ausência de autoridades de robô/sensores. Erro de
descoberta não é grafo vazio. O lock é proteção cooperativa; não impede um
processo externo de aparecer depois e não substitui isolamento físico de torque.

## Gate DDS e replay sem hardware

`DGBOT_ENABLE_SENSOR_TESTS=ON` registra `test_sensors_runtime`. A CI habilita
essa opção no build e inclui o teste em `mock`; execute gates sequencialmente:

```bash
make ci-build
make ci-static
make ci-mock
```

Ou, após compilar o pacote, execute só o gate de sensores:

```bash
source /opt/ros/jazzy/setup.bash
source install/setup.bash
export DGBOT_VALIDATION_DIR="$PWD/artifacts/sensors-validation"
python3 -m pytest src/robot/sensors/validation/test_sensors_runtime.py -q \
  --junitxml="$DGBOT_VALIDATION_DIR/sensors.xml"
```

O teste usa domínio local próprio e publicadores exclusivamente seus; detecta
grafo ocupado antes de produzir dados. Seus processos são encerrados por grupo
próprio. Em sandbox sem sockets, o gate precisa de permissão para DDS local;
não interpretar a restrição como falha dos sensores físicos.

O replay público aceita somente bag SQLite sintético de até 120 s/256 MiB,
com `fixture-manifest.yaml`, `kind: synthetic`, `calibration_id: synthetic-v1`
e SHA-256 cobrindo exatamente `metadata.yaml` e todos os arquivos `.db3`.
A metadata deve declarar os sete tópicos e tipos do contrato offline, sem
comandos, serviços, `/clock` gravado ou TF dinâmico da base. Symlinks/caminhos
fora do diretório, hashes divergentes e bags incompletos são recusados.

```bash
ROS_DOMAIN_ID=191 make sensors-replay BAG=/caminho/do/bag-sintetico
```

O player publica relógio próprio e remapeia os sete tópicos para
`/sensors/replay`; não reescreve headers, não reproduz serviços, não faz loop e
encerra junto com o launch. TF estático preserva QoS transient-local.
Uma volta ao início exigiria uma nova sessão; regressão temporal não é escondida.
Os hashes vinculam arquivos ao manifest, não autenticam hardware ou calibração.
Replay de bags físicos exige a próxima revisão de 14A e não está liberado aqui.

## Continuação física obrigatória

1. Obter manual/protocolo/revisão do OLEI, firmware e capturas autorizadas.
   Só então selecionar driver ou implementar parser/reassembly C++ limitado.
2. Identificar firmware, USB/perfis, wrapper/SDK da D455; selecionar e fixar
   versões compatíveis, sem abrir a primeira câmera disponível por omissão.
3. Decidir a IMU após ensaios e requisitos. Não fabricar orientação ou mudar
   apenas o header para `imu_link`.
4. Aprovar montagem/TF, calibração por unidade, tempo/QoS e tolerâncias físicas.
   A proposta driver/URDF ainda não alterou os XACROs nem a árvore simulada.
5. Aprovar alimentação/montagem e isolamento independente de torque, com
   responsável pela bancada, antes de iniciar drivers físicos.
6. Executar 14C–14F, medir qualidade/recuperação/banda, arquivar bags limitados,
   versões e calibrações por sessão e entregar evidência à Sprint 15.

Os dados históricos e as fontes de aprendizado estão em
[hardware](../hardware.md), [referências](../references.md#estudo-direcionado-à-sprint-14)
e [plano da Sprint 14](../sprints.md#sprint-14--sensores-físicos).

## Execução local — 28/10/2026

Árvore baseada no commit `12b96ac`, com alterações locais. Compilação dos sete
pacotes concluída por `make build PACKAGES=dgbot_bringup`, após o build de
sensores. Sem instalação de drivers/SDK, abertura de dispositivos ou execução
de Gazebo. Resultados e hashes estão no
[registro compacto de evidências](sprint14-evidence.json).

| Verificação | Resultado observado |
|---|---|
| `make test` | 308 casos estáticos/unitários dos sete pacotes, sem erros/falhas/skips; os 27 wrappers CTest explicam o resumo colcon de 335 |
| Sensores, incluídos nos 308 | 26 casos C++ novos, 48 de política/preflight/replay e 17 de regressão simulada estrutural; total 91 |
| Ferramentas Make/Bash | 45 casos aprovados, com executáveis falsos; não iniciam ROS |
| DDS e replay sintéticos | Oito casos aprovados: partida inválida e relógio imutável, avanço/expiração/recuperação, calibração persistente, dados inválidos, TF/publicadores concorrentes, modo físico recusado, replay completo com shutdown, lock de launch e entrada física bloqueada |
| Modelo/TF simulados | Os 30 casos de descrição estão incluídos nos 308; arquivos URDF/XACRO e recursos de simulação não foram alterados nesta entrega |

Os casos de sensores e descrição já integram o total estático; não somar de
novo. As ferramentas e os oito runtimes foram executados separadamente.
O registro guarda contagens por suíte e hashes dos JUnit e fontes alteradas;
logs e bags sintéticos brutos permanecem em `artifacts/`/`build/`, não no Git.

A primeira tentativa DDS esbarrou em `EPERM` do sandbox e revelou o uso de
executor global sem contexto na fixture; a fixture passou a usar executor
próprio. O preflight também passou a recusar socket indisponível antes de
interpretar descoberta vazia. Os aceites posteriores de DDS/replay usaram
permissão para sockets **locais**, não acesso a sensores/CLP/atuadores.

O workflow foi atualizado para registrar o gate opt-in de sensores no job
offline. **CI remota, gates completos `ci-mock`/Gazebo, parser OLEI e testes
físicos não foram executados neste aceite.** A v0.8 formaliza somente a interface
de instrumentação sintética, não uma revisão de TF/calibração física.
