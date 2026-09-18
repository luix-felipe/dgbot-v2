# Relatório da Sprint 8 — 17 de setembro de 2026

## Resultado

**Concluída para simulação.** O gate integrado terminou com `3 passed in
885.96s`: duas execuções independentes com dois circuitos cada, exportação e
reload integral, mais rejeição de autoridade TF duplicada. A divergência
anterior foi corrigida com máscara geométrica por `laser_filters` oficial,
sem alterar física/geometria ou ampliar tolerâncias. Nenhum hardware físico
acionado; o original permanece intocado.

Mapa parcial aprovado para simulação: `maps/factory_floor/sim-v001`.
O aceite não certifica cobertura total da fábrica, calibração, segurança ou
navegação física. Sprint 9 não iniciada. Baseline Git `cf85c4c` com alterações
locais da Sprint 8: não há commit publicado representando esta entrega ainda.

## Aceite final após a correção

Comando executado, com overlay carregado:

```bash
DGBOT_VALIDATION_DIR="$PWD/log/validation/sprint8-box-static-tf" \
  PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -p no:cacheprovider -q -s -x \
  src/autonomy/localization/validation/test_mapping_runtime.py
```

| Execução/circuito | Retorno ground truth (m) | Retorno SLAM (m) | Erro relativo XY (m) | Erro yaw (rad) |
|---|---:|---:|---:|---:|
| 1 / 1 | 0,00077 | 0,02747 | 0,02671 | 0,00685 |
| 1 / 2 | 0,00154 | 0,03202 | 0,03071 | 0,00483 |
| 2 / 1 | 0,00169 | 0,05569 | 0,05411 | 0,00345 |
| 2 / 2 | 0,00004 | 0,04176 | 0,04173 | 0,00143 |

Scan `15,152 Hz` em ambas; áreas conhecidas `141,685` e `142,685 m²`.
P95 de distância entre células ocupadas e superfícies estáticas: `0,08066`
e `0,08192 m`, zero outliers acima de `0,15 m`. A métrica usa ground truth
somente como observador, nunca como entrada do EKF/SLAM. Ambos os rasters
foram inspecionados: estruturas visíveis coerentes, mas regiões desconhecidas
e oclusões permanecem. Não foi feita exploração completa da fábrica.

Relatórios Ceres no modo mapping, sem operações manuais de grafo:

- Execução 1: custo `1,350657e-27 → 1,350657e-27` (sem redução necessária)
  e `0,02367423 → 0,001025318`.
- Execução 2: `0,05261924 → 0,001691436` e
  `0,1197274 → 0,006598162`; término `CONVERGENCE` registrado.

Otimização de loop, erro de retorno e qualidade geométrica foram avaliados
separadamente; não se inferiu loop apenas por `do_loop_closing=true`.
Ambas as execuções registraram uma autoridade por aresta `map→odom` e
`odom→base_footprint`, e reload em grafo limpo com todas as células iguais.
O teste negativo detectou duas autoridades `map→odom` e foi aprovado.

Evidências preservadas para versionamento:
[execução 1](sprint8/run1-summary.json),
[execução 2](sprint8/run2-summary.json),
[teste negativo](sprint8/duplicate-tf-summary.json).
O diretório `sprint8/` também contém logs de mapping/Ceres, TF, export e reload,
e os manifestos originais UNAPPROVED. Os caminhos absolutos nos registros são
os diretórios locais do ensaio; não são pré-requisito para usar o mapa aprovado.
Logs podem mostrar 18/09 em UTC: o aceite ocorreu em 17/09, America/Manaus.

O bundle promovido veio da execução 1: grade `274 × 238`, resolução `0,05 m`,
origem `[-1,704; -3,960; 0]`, `factory_floor-sim`. Raster e configs intactos;
grafo/data comprimidos sem perdas, hashes originais e comprimidos no manifesto.
A aprovação `SIMULATION_ONLY` não altera a revisão dirty registrada na exportação.
Serialização/hash foram validados, **restauração do grafo ainda não**.

Versões: SLAM Toolbox `2.8.5`, laser_filters `2.0.10`, Nav2 map server
`1.3.13`, robot_localization `3.8.3`, ros_gz_sim `1.0.24`, Gazebo `8.15.0`.
Versões Debian completas e hashes de mundo/configs estão nos manifestos.

### Verificação final do workspace

- Build completa isolada em `/tmp/dgbot-sprint8-filter-clean-*`: quatro
  pacotes aprovados, aproximadamente 1 min 24 s com o simulador em execução.
- Após promover o bundle: `53` casos pytest de localização aprovados,
  incluindo integridade do raster, configs e hashes dos grafos descomprimidos.
- Suíte colcon completa: **132 resultados, zero falhas, erros ou skips**;
  quatro pacotes, `11,8 s`. A contagem inclui os wrappers CTest; os três
  casos dinâmicos do gate são executados separadamente, não somados a 132.
- Sintaxe Python, manifests XML/JSON, `git diff --check` e links locais de
  `25` documentos Markdown aprovados.
- Original `/home/luixf/dgbot` limpo em `main`; nenhum commit/push nesta entrega.

Log da suíte final: [colcon](sprint8/final-colcon.log).
Para repetir a suíte, carregar o setup da instalação que corresponde à build;
rodar testes antes de a build terminar ou sem o overlay pode ocultar `gz`/XACRO.

## Revisão dos commits recebidos

Diretório `/home/luixf/dgbot-v2`, branch `main`, inicialmente limpa.
`HEAD` e referência local `origin/main` em `cf85c4c`:

| Commit | Conteúdo |
|---|---|
| `24dbbaf` | workspace limpo e estruturado |
| `1a8f7b7` | contratos iniciais, Sprint 1 |
| `0f6a5c8` | Sprints 2 e 3 |
| `15e7ae8` | Sprints 4 e 6 |
| `5c65f3c` | fábrica simulada |
| `cf85c4c` | Sprint 7: CAD, movimento, EKF, monitor e evidências |

Foi usado o backlog atual `docs/sprints.md`, não os diretórios de sprint
removidos da implementação anterior. Evidências históricas da Sprint 7 foram
lidas. A retomada executou a suíte completa e o perfil integrado da Sprint 8;
não equivale a reexecutar todos os gates dinâmicos históricos da Sprint 7.

## Entregas

- `mapping_sim.launch.py`: composição do perfil EKF com SLAM async oficial
  e lifecycle/autostart, sem Nav2 nem segunda autoridade de odometria.
- `slam_mapping.yaml`: scan, frames, relógio, resolução e loop closing explícitos.
- RViz para mapa/scan e reload isolado por map server lifecycle.
- `save_mapping_bundle`: exportação finita PGM/YAML + grafo + manifesto com
  hashes/versões, sem aprovação automática nem sobrescrita.
- `maps/` reservado à promoção manual após aceite; exploração em `artifacts/`.
- Gate isolado: dois circuitos em duas execuções, retorno/ground truth e
  recarregamento célula a célula.
- Observador C++ de GIDs TF por aresta, com teste negativo de duplicação.
- Máscara `LaserScanBoxFilter`: `/scan` bruto preservado, SLAM em `/scan/slam`.
- Regressões de tipagem ROSIDL, argumentos do map saver e métrica de superfície.

## Histórico de diagnóstico após a primeira instalação

- Diretório `/home/luixf/dgbot-v2`, branch `main`; baseline continua `cf85c4c`.
- Build dos quatro pacotes: aprovada em `49,4 s`.
- Suíte completa após instalação: `123` resultados, zero falhas/erros/skips.
- Após novas regressões: `52` casos pytest no pacote de localização; aprovados.
- Suíte completa antes da promoção do mapa: `131` resultados, zero falhas/erros/skips,
  quatro pacotes, em build/install isolados e overlay explicitamente carregado.
- Teste negativo DDS de autoridade duplicada: `1 passed`, sem iniciar robô.
- Primeiro circuito ampliado: retorno ground truth `0,00169 m`, retorno SLAM
  `1,66226 m`, erro relativo `1,66174 m`, erro yaw `0,03146 rad`: **FAIL**.
- Ajustar somente vizinhança do grafo à posição do sensor não resolveu:
  posições por trecho ainda divergiram; esse ensaio foi interrompido sem aceite.
- Leitura independente, somente observação: `320/819` retornos abaixo de
  `0,5 m`, mínimo `0,20691 m`; raios laterais/traseiros de `0,21–0,33 m`
  atingem o CAD do próprio robô. O EKF segue consistente com deslocamento real.
- `map_saver_cli --help` instalado confirmou `-t` como tópico; corrigido para
  `-t /map --mode trinary`, em vez de `-t trinary`.
- rclpy Jazzy entrega metadados como dict sem GID: auditoria movida para C++.
  Comandos agora convertem explicitamente componentes para float, evitando
  abort da conversão C ROSIDL. Teardown limpa grupos próprios mesmo após Ctrl-C.

Logs locais: `log/validation/sprint8-host`, `sprint8-loop-route`,
`sprint8-sensor-neighborhood`, `sprint8-tf-negative` e builds/testes
`log/sprint8-*`. Não estão publicados no Git. Falhas/ensaios interrompidos
nunca foram promovidos a PASS. As tolerâncias de retorno foram preservadas.

### Correção aplicada após a instalação adicional

O SLAM Jazzy consultado **não implementa `min_laser_range`**: o mínimo vem do
header do scan. Esse parâmetro foi removido, não utilizado como correção.
A máscara oficial remove pontos dentro de uma caixa X/Y ±`0,35 m` em
`base_footprint`; não muda física, geometria ou `/scan` bruto. Configuração e
dependência estão declaradas. A exportação preserva configuração/hash da
máscara; o operador deve informar a máscara efetivamente usada quando houver
override (`--scan-filter-config`).

Dependência adicional instalada pelo operador:

```bash
sudo apt-get install ros-jazzy-laser-filters
```

A versão instalada é `laser_filters 2.0.10`. O primeiro ensaio após a
instalação abortou no pré-filtro TF opcional com
`timer interface not set before call to waitForTransform`. Foi mantido
`tf_message_filter_target_frame: ''`; o BoxFilter usa seu listener próprio
para a transformação estática. O RViz passou a mostrar `/scan/slam` como
entrada principal, mantendo `/scan` bruto opcional para diagnóstico.

`sudo -n` havia retornado `a password is required`; a instalação foi feita
no terminal do operador, sem receber senha pelo chat. O gate completo foi
reiniciado com as tolerâncias originais. O ensaio abortado está em
`log/validation/sprint8-filter-installed`, sem aceite.

## Histórico anterior à instalação

## Verificações executadas

| Verificação | Resultado |
|---|---|
| Build completa isolada em /tmp | 4 pacotes aprovados em 48,3 s |
| Rebuild final dgbot_localization | aprovado |
| Suite selecionada offline | 69 testes aprovados |
| colcon test de dgbot_localization | 6 suites aprovadas, 45 casos pytest |
| Launch reload --show-args no install | aprovado, argumentos map/use_sim_time |
| Exportador instalado --help | aprovado |
| Sintaxe Python, XML do manifest, diff --check | aprovados |
| Links locais Markdown | verificados, sem link quebrado |
| Suite colcon completa | falha por xacro ausente nos testes prévios de modelo |
| Gate integrado Sprint 8 | 2 erros de preflight: slam_toolbox ausente |

A suíte completa produziu `123` resultados, `37` falhas e nenhum skip/erro.
Essa contagem inclui wrappers CTest: são `33` falhas de casos pytest prévios
(22 description, 6 hardware, 5 sensors) por `FileNotFoundError: xacro`, mais
4 wrappers reprovados. Não são 37 defeitos novos de mapeamento.
Todos os casos offline de mapeamento e estimação local passaram.

Os novos 31 casos exercitam configuração/frames/QoS, construção real de
LaunchDescription, validação PGM/YAML, metadados inválidos, raster truncado ou
sem informação, sobrescrita, versão insegura, sucesso de exportação/hashes,
falha de serialização, timeout e recusa de relógio físico. Serviços externos
nos testes offline são fakes; não comprovam os serviços reais do SLAM.

Build/logs/resultados ficaram em `/tmp/dgbot-sprint8-*`, sem reutilizar overlays
antigos. São evidências locais efêmeras, não arquivos publicados. Código e
comandos de reprodução estão disponíveis nesta entrega.

## Bloqueio inicial (resolvido pelo operador)

`ros2 pkg prefix` não encontrou `slam_toolbox`, `nav2_map_server`,
`robot_localization`, `ros_gz_sim`, `gz_ros2_control` nem controlador Mecanum;
`xacro` também está ausente. A instalação com sudo não ocorreu:
`sudo: a password is required`.

As dependências acima e `laser_filters` foram instaladas na retomada.
Resíduo pequeno com loop habilitado não comprova otimização: o gate também
exige relatórios Ceres e alinhamento das superfícies do mapa.

Procedimento: [validação do mapeamento](mapping.md).
Arquitetura: [mapeamento 2D](../architecture/mapping.md).

Nenhum commit ou push foi criado. O original `/home/luixf/dgbot` continua
limpo em `main`.
