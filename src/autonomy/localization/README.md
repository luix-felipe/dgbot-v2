# dgbot_localization

Perfil de estimação de estado local do DGBOT-V2 com `robot_localization`.

O EKF publica `/odometry/filtered` e, neste perfil, é a única autoridade de
`odom -> base_footprint`. A odometria Mecanum fornece `vx/vy`; a IMU fornece
somente velocidade angular `wz`. Pose de rodas, yaw de rodas, orientação
absoluta e aceleração da IMU não são fundidos na configuração inicial.

Execução integrada:

```bash
ros2 launch dgbot_localization localization_sim.launch.py
```

O launch abre a fábrica, RViz, sensores, EKF, `dgbot_safety` e
`/ground_truth/odom`. Produtores publicam nas entradas `/cmd_vel/{nav,teleop}`;
`/cmd_vel/test` só é habilitado pelos gates. A autoridade final fornece
`/cmd_vel/safe`. As covariâncias atuais são uma
linha de base de simulação, não parâmetros aprovados para o hardware físico.

O comando `TwistStamped` deve usar `header.frame_id=base_footprint` e stamp
no relógio da simulação. Ele também entra na predição do EKF, com timeout
`0,5 s` igual ao controlador. Isso não torna o comando uma medição nem
substitui a parada independente de segurança.

O nó C++ `localization_health_monitor` publica `/localization/healthy` e
diagnósticos das entradas, saída e unicidade do TF. Uma saída EKF recente pode
ser apenas predição: nunca use sua taxa de publicação como prova de sensores
saudáveis. O monitor não publica comandos nem substitui safety.

Gate dinâmico completo, somente software:

```bash
python3 -m pytest -q -s \
  src/autonomy/localization/validation/test_localization_runtime.py
```

O runner usa DDS/Gazebo isolados e fecha seus próprios processos. Exercita 16
movimentos, covariâncias, TF, sensores ausentes/atrasados/inválidos e reinício
do EKF com pose restaurada. Logs e `summary.json` são mostrados ao final.

O procedimento de aceite está em `docs/validation/localization.md` na raiz do
workspace.

## Mapeamento — Sprint 8

Perfil aprovado em duas execuções independentes, somente em simulação:

```bash
ros2 launch dgbot_localization mapping_sim.launch.py
```

Reutiliza o perfil acima e adiciona SLAM Toolbox: `/map` e `map -> odom`.
Não iniciar outro perfil de robô/map server/AMCL em paralelo. O SLAM recebe
`/scan/slam` e odometria por TF; somente o EKF mantém `odom -> base_footprint`.
O filtro oficial `laser_filters` mascara o footprint simulado sem modificar
`/scan` bruto; essa dependência é obrigatória no perfil de mapeamento.

`ros2 run dgbot_localization save_mapping_bundle --help` documenta a ferramenta
finita de exportação YAML/PGM + grafo + manifesto. Artefatos permanecem
UNAPPROVED até aceite. `saved_map.launch.py map:=/caminho/map.yaml` recarrega
apenas o mapa, sem localizar o robô nem comandar movimento.

Gate opt-in: `validation/test_mapping_runtime.py`. Procedimento, tolerâncias,
limites do teste de retorno/loop: `docs/validation/mapping.md`.
Evidências: `docs/validation/sprint8-report.md`; mapa parcial aprovado para
simulação: `maps/factory_floor/sim-v001/map.yaml`, na raiz do workspace.
Novas exportações continuam UNAPPROVED; o aceite não é automático.
