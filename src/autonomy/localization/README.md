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

O launch abre a fábrica, RViz, sensores, EKF e `/ground_truth/odom`. O comando
de movimento continua sendo `/cmd_vel/safe`. As covariâncias atuais são uma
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
