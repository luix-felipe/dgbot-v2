# Validação do mapeamento — Sprint 8

## Estado em 17/09/2026

Gate integrado **aprovado para simulação**: duas execuções com dois circuitos
cada, otimização automática registrada, exportação/reload integral e teste
negativo de TF duplicado. Evidências no
[relatório da Sprint 8](sprint8-report.md). Mapa parcial promovido:
`maps/factory_floor/sim-v001`, exclusivo da simulação.
O último baseline recebido é `cf85c4c` (Sprint 7); o working tree desta
entrega ainda não é uma revisão publicada.

As dependências Jazzy/Harmonic foram instaladas pelo operador. A build dos
quatro pacotes e a suíte completa passaram. A dependência adicional
`ros-jazzy-laser-filters` também foi instalada, versão `2.0.10`.
O aceite veio dos ensaios deste perfil, não da instalação nem das evidências
das Sprints anteriores. O AMR físico não foi acionado.

## 1. Dependências e build

Na máquina de desenvolvimento, sem hardware físico conectado:

```bash
cd /home/luixf/dgbot-v2
source /opt/ros/jazzy/setup.bash
sudo apt install python3-rosdep
# Executar rosdep init apenas se /etc/ros/rosdep/sources.list.d não estiver configurado.
sudo rosdep init
rosdep update
rosdep install --from-paths src --ignore-src --rosdistro jazzy -r -y
colcon build --symlink-install
source install/setup.bash
colcon test --return-code-on-test-failure
colcon test-result --verbose
```

Confirmar `ros2 pkg prefix slam_toolbox`, `nav2_map_server` e
`robot_localization`. O mapa não pode compensar ausência de TF/odometria.

## 2. Inspeção manual

```bash
ros2 launch dgbot_localization mapping_sim.launch.py
```

Em outro terminal com o overlay carregado:

```bash
ros2 lifecycle get /slam_toolbox
ros2 topic hz /scan
ros2 topic hz /scan/slam
ros2 topic info --verbose /map
ros2 topic echo --once /localization/healthy
ros2 run tf2_ros tf2_echo map base_footprint
ros2 run tf2_ros tf2_echo odom base_footprint
ros2 param dump /slam_toolbox
ros2 param dump /scan_to_scan_filter_chain
```

Observar mapa e scan no RViz (`map` como fixed frame), alinhamento das paredes
e ausência de parede duplicada/salto de pose. Não rodar um segundo bringup.
O perfil não publica movimento automaticamente e não implementa safety físico.
Retornos do próprio chassi permanecem no `/scan` bruto; o SLAM recebe
`/scan/slam`, com máscara geométrica do footprint. O alcance mínimo do LiDAR
continua `0,05 m`. Verificar os dois tópicos; não reutilizar a máscara como
cadeia de proteção.

## 3. Gate headless reproduzível

Tolerâncias declaradas antes do primeiro aceite:

| Métrica | Limite |
|---|---|
| Repetições independentes | 2, cada uma com 2 circuitos fechados |
| Percurso | retângulo x=4..6 m, y=-2..2 m, início (4,2), yaw pi, corredor leste |
| Velocidade linear | 0,15 m/s, sem rotação comandada |
| Frequência de scan em tempo simulado | 12–18 Hz; gap máximo 0,5 s |
| Área conhecida do mapa | pelo menos 20 m², incluindo células livres e ocupadas |
| Autoridades TF | exatamente 1 para cada map→odom e odom→base_footprint |
| Retorno físico ao ponto inicial | erro XY ≤ 0,15 m |
| Retorno SLAM ao ponto inicial | erro XY ≤ 0,20 m |
| Erro relativo SLAM/ground truth no retorno | ≤ 0,15 m e ≤ 0,10 rad |
| Alinhamento das células ocupadas com superfícies do mundo | erro P95 ≤ 0,15 m; até 5% de outliers acima de 0,15 m |
| Otimização automática de loop | pelo menos um relatório Ceres com custo final ≤ inicial |
| Recarregamento isolado | dimensões/origem/resolução e todas as células iguais ao raster salvo |

```bash
export DGBOT_VALIDATION_DIR="$PWD/log/validation/sprint8_$(date +%Y%m%d_%H%M%S)"
python3 -m pytest -q -s \
  src/autonomy/localization/validation/test_mapping_runtime.py
```

Neste host, os três casos levaram aproximadamente 15 minutos; o ritmo depende
da renderização dos sensores e da carga de CPU. Acompanhar as linhas por trecho
e os logs no diretório escolhido, sem confundir tempo de parede com `/clock`.

O runner escolhe domínio DDS/partição Gazebo próprios, recusa domínio ocupado,
espera prontidão e encerra somente processos que criou. Não inicia outro
produtor de comandos no mesmo domínio. Os comandos usam relógio simulado,
stamp válido e frame `base_footprint`; perda de scan/TF/saúde aborta o trajeto
e envia zero. O watchdog do controlador permanece a barreira de simulação;
não é autorização para hardware físico.

Cada repetição mantém logs, bundle e `summary.json` (PASS/FAIL). Falha de
preflight gera `summary.json` BLOCKED e aparece no pytest antes de iniciar
Gazebo. Reusar um diretório já
ocupado não é permitido. Como alternativa, registrar pelo colcon com
`-DDGBOT_ENABLE_MAPPING_TESTS=ON` na build; por padrão o teste dinâmico é opt-in.

### O que significa avaliar loop closing

O gate separa três evidências: erro de retorno, relatórios de otimização Ceres
e alinhamento das células ocupadas com as superfícies das caixas estáticas do
mundo, antes/depois do percurso. **Resíduo pequeno não prova loop closing**.
No modo mapping, sem operações manuais no grafo, o Karto chama `CorrectPoses`
ao aceitar um fechamento automático; o solver registra os custos com
`debug_logging=true`. O teste exige esse relatório e objetivo não crescente.
Essa inferência está baseada no
[Mapper 2.8.5](https://github.com/SteveMacenski/slam_toolbox/blob/2.8.5/lib/karto_sdk/src/Mapper.cpp)
e no [CeresSolver 2.8.5](https://github.com/SteveMacenski/slam_toolbox/blob/2.8.5/solvers/ceres_solver.cpp).
Inspecionar também o raster: a métrica de superfície não certifica cobertura
total, ausência de toda parede duplicada ou precisão física.

O observador C++ `tf_authority_probe`, compilado com `BUILD_TESTING=ON`, conta
GIDs DDS por aresta TF. Um teste negativo verifica sua rejeição de publicadores
duplicados. A API Python rclpy do Jazzy não expõe GID no callback de mensagem.

No `laser_filters 2.0.10` instalado, manter
`tf_message_filter_target_frame: ''`: habilitar o pré-filtro TF opcional causa
`timer interface not set before call to waitForTransform`. O BoxFilter continua
usando seu listener próprio para a transformação estática laser→base.

## 4. Exploração e salvamento manual

Explorar corredores livres lentamente com um único produtor de teste
`TwistStamped` temporizado; parar antes de exportar. Não reutilizar stamp zero
ou comando infinito. O gate acima já fornece uma exploração automática mínima;
Nav2 e exploração autônoma não são escopo desta sprint.

```bash
ros2 run dgbot_localization save_mapping_bundle \
  --output "$PWD/artifacts/maps/factory-v001" \
  --version factory-v001 --environment factory_floor-sim \
  --world "$PWD/src/robot/description/worlds/factory_floor.sdf" \
  --slam-config "$PWD/src/autonomy/localization/config/slam_mapping.yaml" \
  --workspace "$PWD"
```

O operador precisa informar o arquivo do mundo/config realmente usados; hashes
de arquivos não descobrem um ambiente diferente automaticamente. O manifesto
registra `UNAPPROVED`, não certifica cobertura total da fábrica nem precisão
física. Não retomar SLAM a partir de YAML/PGM; continuação exige posegraph/data
e será validada em incremento posterior.

Encerrar o perfil completo e, em uma execução limpa, carregar o raster:

```bash
ros2 launch dgbot_localization saved_map.launch.py \
  map:="$PWD/artifacts/maps/factory-v001/map.yaml"
ros2 lifecycle get /map_server
ros2 topic echo --once --qos-durability transient_local /map
```

Para o mapa já aprovado em simulação, trocar o argumento por
`map:="$PWD/maps/factory_floor/sim-v001/map.yaml"`.

Map server não publica pose nem TF. Para inspecionar o mapa em RViz isolado,
usar `map` como fixed frame. Para futuras missões, adicionar localizador, não
uma transformação estática inventada de `map` para `odom`.

## 5. Aprovação

Somente após build/test limpos, dois gates PASS, inspeção visual e avaliação
explícita de loop, copiar o bundle completo para `maps/<ambiente>/<versao>/`,
registrar relatório de aceite e atualizar `docs/sprints.md`. Nunca aprovar mapa
físico usando apenas o cenário simulado. Sequência de mapas:
[mapas aprovados](../../maps/README.md).
