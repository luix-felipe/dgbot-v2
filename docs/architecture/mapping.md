# Mapeamento 2D — Sprint 8

Perfil aprovado para simulação em 17/09/2026; ver
[relatório de aceite](../validation/sprint8-report.md). Não validado no AMR físico.
SLAM fica no domínio `autonomy`, no pacote `dgbot_localization`, separado do
perfil EKF. Não há nó de SLAM próprio nem cópia de algoritmo de terceiros.

## Composição

```text
mapping_sim.launch.py
├── localization_sim.launch.py → fábrica, rodas, sensores, EKF, monitor
├── laser_filters → máscara do chassi: /scan → /scan/slam
└── slam_toolbox/online_async_launch.py → SLAM em modo mapping

scan/slam + TF odom→base→laser → SLAM → map + TF map→odom
odom/raw + imu/data      → EKF  → odometry/filtered + TF odom→base_footprint
```

O SLAM consulta odometria por TF; não assina `odometry/filtered` como entrada
adicional. Ground truth continua exclusivamente observador de validação.
Não iniciar `factory_sim`, `localization_sim`, AMCL ou map server em paralelo
com o perfil de mapeamento: a composição já inclui o robô inteiro.

| Interface | Dono neste perfil | Contrato |
|---|---|---|
| `/scan` | bridge Gazebo | LaserScan, laser_frame, sensor_data, 15 Hz alvo |
| `/scan/slam` | laser_filters oficial | scan com retornos dentro do footprint mascarados como NaN; reliable, volátil |
| `/map` | SLAM Toolbox | OccupancyGrid, map, reliable/transient-local |
| `map -> odom` | SLAM Toolbox | TF dinâmico, período alvo 0,05 s |
| `odom -> base_footprint` | EKF | controlador com enable_odom_tf=false |
| `/cmd_vel/test` | produtor isolado de ensaio | TwistStamped temporizado em base_footprint; habilitado somente pelo gate |
| `/cmd_vel/safe` | `dgbot_safety` | saída exclusiva para controlador e predição do EKF |

O SLAM usa lifecycle/autostart oficiais do Jazzy. Não são usados atrasos fixos
para tentar adivinhar prontidão; o gate espera mapa, scan, saúde e TF.
A saúde do EKF não certifica qualidade do mapa nem bloqueia comandos por si só.

## Parâmetros iniciais

`config/slam_mapping.yaml` fixa resolução `0,05 m`, atualização do mapa `2 s`,
intervalo mínimo entre scans `0,1 s`, deslocamento/rotação mínimos de
`0,15 m/rad` e loop closing habilitado. O `/scan` bruto mantém `0,05–25 m`.
A leitura de diagnóstico
encontrou 320/819 raios com retornos próprios de aproximadamente `0,21–0,33 m`.
`slam_scan_filter.yaml` configura o `LaserScanBoxFilter` oficial: caixa em
`base_footprint`, X/Y entre `-0,35` e `+0,35 m`, Z entre `-0,10` e `0,65 m`.
Somente retornos dentro dessa caixa são mascarados na entrada `/scan/slam`;
não há mudança de geometria, colisões ou alcance mínimo do sensor.
A margem de `0,05 m` por lado também mascara pontos nessa margem: medir o
footprint real antes de transferir a configuração. `/scan` bruto permanece
disponível; o filtro não é cadeia de segurança nem sensor de proteção.
Não usar `min_laser_range`: esse parâmetro não é implementado no Jazzy
consultado, cujo mínimo vem do header LaserScan.
As vizinhanças do grafo usam a posição do sensor (`use_scan_barycenter=false`),
evitando que o centro dos retornos em corredores com oclusões substitua a
posição percorrida. `debug_logging=true` mantém relatórios Ceres para o gate;
esses logs de desenvolvimento não devem ser tratados como telemetria física.
São baselines de software, não calibração física. Não habilitar `restamp_tf`
para esconder dados antigos; corrigir fonte de tempo/TF.

`slam_params_file` permite uma configuração explícita de ensaio. A exportação
confere os parâmetros essenciais do nó contra o arquivo informado e preserva
uma cópia; parâmetros adicionais devem ser revisados no dump completo.
`scan_filter_params_file` seleciona explicitamente a máscara. Preservar esse
arquivo junto às evidências do ensaio; alterar a máscara muda a entrada SLAM.

## Persistência

- YAML/PGM: mapa raster para map server/AMCL; não contém grafo de SLAM.
- `.posegraph`/`.data`: estado serializado do SLAM para futura continuação.
  No bundle versionado, estão comprimidos sem perdas como `.gz`; descomprimir
  antes de futura restauração. A restauração do grafo ainda não foi validada.
- `manifest.json`: versão, ambiente, origem, resolução, revisão Git, estado
  dirty, hashes, versões de pacotes e contrato essencial em runtime;
- `slam_scan_filter.yaml`: máscara declarada pelo operador e hash, para
  reproduzir a entrada SLAM. O manifesto não descobre automaticamente override
  da máscara ou troca do mundo em runtime.

`save_mapping_bundle` é uma ferramenta finita de exportação, não um nó Python
de produção contínua. Invoca o map saver oficial sem shell e o serviço tipado
`serialize_map`; não usa o wrapper `slam_toolbox/save_map`. Não sobrescreve
diretórios existentes e nunca aprova um mapa automaticamente.

Parar o robô antes de exportar: raster e grafo são salvos sequencialmente,
não como snapshot transacional. Falhas deixam artefatos parciais sem manifesto
de sucesso. Manter o mundo/relógio rodando até o fim da exportação.

`saved_map.launch.py` inicia somente map server e ativa seu lifecycle. Carregar
`/map` não localiza o robô nem cria `map -> odom`; isso será responsabilidade
do perfil de localização/navegação posterior.

## Referências e limites

APIs e comportamento consultados em 17/09/2026:
[launch oficial Jazzy do SLAM Toolbox](https://github.com/SteveMacenski/slam_toolbox/blob/jazzy/launch/online_async_launch.py),
[parâmetros oficiais Jazzy](https://github.com/SteveMacenski/slam_toolbox/blob/jazzy/config/mapper_params_online_async.yaml),
[SerializePoseGraph Jazzy](https://github.com/SteveMacenski/slam_toolbox/blob/jazzy/srv/SerializePoseGraph.srv)
e [map I/O do Nav2 1.3.13](https://github.com/ros-navigation/navigation2/blob/1.3.13/nav2_map_server/src/map_io.cpp).
Filtro:
[LaserScanBoxFilter oficial](https://github.com/ros-perception/laser_filters/blob/ros2/include/laser_filters/box_filter.h).
Foi feita implementação própria de composição/exportação/testes contra essas
APIs; nenhum algoritmo ou arquivo upstream foi copiado integralmente.

Execução, tolerâncias e limites: [validação do mapeamento](../validation/mapping.md).
