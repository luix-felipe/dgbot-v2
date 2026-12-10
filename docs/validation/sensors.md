# Sensores físicos e instrumentação offline — Sprint 14

## Estado e limites

Em 28/10/2026, o responsável informou **OLEI LR-1BS5H e RealSense D455**.
A foto recebida em 27/11/2026 confirma a etiqueta do LiDAR. Firmware, driver
e protocolo aplicável à unidade permanecem pendentes. A IMU integrada da
D455 continua candidata.
[Inventário de 14A](sensors-inventory.yaml) e
[ficha do LiDAR no inventário físico](../hardware.md#sensores-físicos).

A entrega de software implementa **parte de 14B**: monitor C++ passivo,
política sintética, preflight, fixtures e replay restrito. A revisão de
01/12/2026 acrescenta um [parser offline OLEI](#parser-offline-do-lidar-olei).
Driver e composição físicos, extrínsecas reais, gravação em bancada e
gates 14C–14F continuam pendentes.

`dgbot_bringup/real_sensors.launch.py` recusa execução antes de iniciar nós.
O Makefile conserva `real-sensors`, `real` e `hybrid` bloqueados. Não remover
esses gates para experimentar o hardware ou usar a fixture como substituto.

## Parser offline do LiDAR OLEI

`olei_packet` é uma biblioteca C++17 em `dgbot_sensors` que decodifica
datagramas já disponíveis em memória. O formato de referência tem 1.240 bytes
em little-endian e usa a revisão de protocolo `0x0200`. A implementação foi
escrita a partir da especificação e conferida com a documentação histórica do
DGBOT em `faa4ae8`, sem reutilizar o driver Python legado. A referência cobre
a família LR-1F/LR-1BS. A aplicação exata ao firmware da unidade LR-1BS5H
instalada fica pendente de confirmação.
[Protocolo OLEI CPEN-1F/1BS-202012](https://cdn.robotshop.com/rbm/54696a9c-3d36-46d3-9713-0702899f1a68/0/00abc3ea-dc41-4ca6-965a-96bd5c9bb4aa/ce0c44e2_cpen-1f1bs-202012-2d.pdf).

Os PDFs recebidos em 01/12/2026 descrevem dois layouts distintos. O protocolo
de família `CPEN-1F/1BS-202404` mantém os 1.240 bytes e `0xFEF0010F`. O guia
`QSCN-LR-1BSXH` descreve tamanho variável, identificador `0xFAF0`, cabeçalho de
20 bytes, blocos de três bytes e CRC32. Os dois documentos indicam valor de
versão `0x0200` no pacote. O parser atual aceita o primeiro layout. A seção
web do guia XH cita o LR-1BS5D-C1. A captura parcial descrita abaixo orienta
a escolha do decoder para a unidade do DGBOT.
[Protocolo de família v2.1](../datasheets/20240416082058_5048.pdf) e
[guia rápido LR-1BSXH](../datasheets/20240416081751_7883.pdf).

O decoder valida tamanho, identificador, versão, escala de distância, faixa
do relógio do dispositivo e ângulo. Preserva as 150 posições dos blocos,
a hora bruta do dispositivo em milissegundos, os campos de identificação e
o byte de falhas. Um bloco marcado inválido no protocolo fica vazio na
estrutura decodificada. Uma amostra presente com distância bruta zero fica
representada como dado bruto para interpretação posterior. Em erro estrutural,
o retorno identifica a falha e a saída anterior permanece intacta.

`test_olei_packet` usa datagramas construídos em memória, incluindo entrada
malformada, versão incompatível, bloco ausente e limites de ângulo, distância
e relógio. Montagem da varredura, identificação de perda entre datagramas,
sincronização do relógio e publicação de `LaserScan` ficam para a próxima
etapa. O parser não abre sockets ou dispositivos.

No NUC, em 01/12/2026, `make build PACKAGES=dgbot_sensors` compilou o pacote
e suas dependências. `make test PACKAGES=dgbot_sensors` aprovou os 100 casos
estáticos do pacote, incluindo os nove do parser. A contagem usa os casos
dos XMLs do pacote.

### Primeira evidência de bancada do LiDAR

Em 02/12/2026, o operador apresentou uma captura passiva de cinco datagramas
na Ethernet do NUC. Cada um anunciou 1.240 bytes de carga UDP e mostrou o
identificador `0xFEF0010F`, versão `0x0200`, escala de 1 mm por unidade e o
código de modelo `LR-1BS5` transmitido no protocolo. A etiqueta fotografada
da unidade registra `LR-1BS5H`. Os campos observados correspondem ao layout
esperado pelo parser atual.

O limite de 64 bytes por quadro deixou visíveis só os 22 primeiros bytes
da carga UDP. O tempo do sensor, o estado de rotação e os blocos dos raios
ficaram fora dessa primeira amostra.

Na captura seguinte, o operador registrou 40 quadros completos. O ensaio
offline extraiu as cargas UDP do PCAP e as passou à biblioteca C++ compilada
`libolei_packet.a`. O decoder aceitou **40 de 40 datagramas** sem erro
estrutural. Todos informaram escala de 1 mm por unidade, valor de rotação
600 e byte de falhas zero. Foram decodificados 5.800 blocos com ângulo e
200 marcadores de bloco inválido, preservados como ausentes.

Entre quatro cruzamentos de zero, a amostra contém **três voltas completas**
de 1.600 ângulos distintos, com passos alternados de 0,22° e 0,23°. A janela
bruta de 45° a 315° contém 1.201 raios em cada volta. Os intervalos entre
os pacotes que contêm os cruzamentos ficaram próximos de 100 ms, coerentes
com aproximadamente 10 Hz. O arquivo bruto permanece em artefato local.

Esse resultado valida a decodificação de uma amostra real em memória. A
montagem da varredura e o ensaio com alvos conhecidos ainda precisam tratar
perdas/reordenação, a semântica de distâncias zeradas e o tempo do primeiro
raio. A publicação de `/scan` e o aceite físico de 14C continuam pendentes.

### Inspeção visual do fluxo de bancada

Na pasta local de artefatos do ensaio, a ferramenta de inspeção pode ler um
fluxo PCAP Ethernet fornecido pelo operador em stdin (`--fluxo-pcap`). Nesse
modo não repete as três voltas salvas, não abre a interface do LiDAR e não
envia tráfego para o equipamento. O decoder C++ é reutilizado. Só são
exibidas voltas completas no padrão angular observado nessa unidade; falta
de uma volta válida por 1 s limpa a nuvem e aparece no terminal. A nuvem
`PointCloud2` e os frames de bancada ficam em um domínio ROS local separado
do AMR. O ângulo continua relativo, sem calibração de direção ou montagem.

Em ensaio local com dados em memória, o PCAP original produziu três voltas;
com um datagrama removido, a volta incompleta foi descartada. Em tela
virtual, uma segunda sequência com distâncias modificadas em 1 m alterou
a nuvem renderizada pelo RViz. A interrupção do fluxo removeu os pontos da
tela. Isso valida a ferramenta de inspeção; não é ensaio ao vivo no sensor,
driver para `real_sensors` ou liberação do gate 14C.

O inicializador local de bancada `run_olei_live.sh` usa captura passiva com
`tcpdump --immediate-mode` e `-U`, para evitar a entrega em rajadas ao
visualizador. O primeiro reduz a espera na captura; o segundo libera cada
registro PCAP para o pipeline. O inicializador não altera a rotação do
sensor. A regularidade deve ser medida no tópico de bancada depois de
reiniciar a captura com esse inicializador.

### Alvo fixo a uma distância medida

O operador considerou validada a inspeção visual ao vivo no RViz e no
terminal. O painel confirmou a configuração de 1.200 RPM (20 Hz nominais).
Isso não mede a exatidão das distâncias nem confirma por si só a regularidade
da nuvem depois da habilitação do modo imediato.

Primeiro caso: com a tração inibida, manter o LiDAR e um painel fosco
imóveis. Posicionar o centro do painel na altura do plano de medição, com
a face perpendicular à linha até o sensor e sem objetos à frente. Medir
com trena da origem óptica até a face; se a origem não estiver marcada,
registrar o ponto físico de referência e o possível desvio. Conferir antes,
no RViz ou no terminal, que o setor escolhido está contido no painel.
O zero de bancada é relativo ao recorte e não equivale à frente do robô.

Na pasta local da bancada, `run_olei_target.sh DISTANCIA_M ANGULO MEIA_LARGURA`
faz uma captura passiva de 12 s. Cada execução grava um novo diretório em
`artifacts/` com PCAP, log do capturador e relatório JSON. Para um alvo
centrado a 1,00 m, usar `1.00 0 2`; se o painel estiver em outro ângulo,
usar o ângulo observado. Enviar o relatório e anotar material do alvo, a
referência usada na trena e a posição do painel.

O relatório usa a mediana dos retornos por volta dentro do setor. Compara
essa distância à referência sem escolher pontos por proximidade à leitura
esperada. Reporta cobertura, erro mediano, P95 do erro absoluto por volta e
intervalos entre voltas completas pelos timestamps do host no PCAP. Essa
cadência não é a latência até o RViz. Repetir em 0,5 m e 2 m depois de
avaliar a primeira captura; não aprovar precisão com alvo/fundo misturados
ou origem da trena desconhecida. O gate 14C continua pendente.

### LaserScan real em bancada, antes do SLAM

Com a tração inibida e a visualização anterior encerrada, o operador pode
iniciar `run_olei_live.sh --scan` na pasta local do ensaio. A captura
continua passiva. O teste publica somente `/olei/bancada/scan`
(`sensor_msgs/msg/LaserScan`, SensorDataQoS, domínio DDS local 195), com
TF estática dos frames de bancada. Não inicia SLAM/Nav2, não emite odometria
e não publica no `/scan` operacional. No RViz, conferir os alvos primeiro em
posição conhecida e depois em lados opostos. A orientação é relativa ao
recorte, não calibrada no chassi.

Cada mensagem representa uma volta completa no padrão observado, recortada
em 1.201 posições de −135° a +135°, com passo nominal de 0,225°. O parser
recusa uma volta com perda angular; retornos zero ou fora da faixa de
bancada são desconhecidos (`NaN`), não evidência de espaço livre. O timestamp
é o de recepção no host do pacote que contém o primeiro raio do recorte,
uma aproximação da aquisição. O período vem dos cruzamentos de zero bruto;
`time_increment` usa o período dividido por 1.600, não por 1.200.
Sincronização do relógio do sensor e odometria ainda não foram validadas.

Em teste offline no NUC, as duas aquisições existentes geraram 3 e 238
scans, com período mediano de 100 e 50 ms, respectivamente. A remoção de
um datagrama descartou a volta incompleta. Em tela virtual, o RViz recebeu
e renderizou scans do PCAP, removeu os pontos após interrupção do fluxo e
não apareceu publicador em `/scan` nem em `/cmd_vel/safe`. Isso não
constitui novo ensaio físico nem aprovação para SLAM ou tração.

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
