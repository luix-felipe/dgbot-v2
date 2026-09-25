# dgbot_safety

Autoridade única de comandos de movimento do DGBOT-V2. O nó C++
`command_safety` arbitra intenções temporizadas de navegação, teleop e teste e
é o único produtor autorizado de `/cmd_vel/safe`.

```text
/cmd_vel/nav -----\
/cmd_vel/teleop ---+--> command_safety --> /cmd_vel/safe
/cmd_vel/test ----/             ^
                         /safety/estop
```

Prioridade padrão: teste autorizado > teleop > navegação. A fonte de teste é
bloqueada por padrão e só deve ser habilitada em gates isolados. Todo comando
deve ser `TwistStamped`, usar `base_footprint`, conter timestamp recente e
respeitar os limites configurados. Ausência, expiração, relógio congelado,
comando inválido, desabilitação, publisher concorrente ou E-stop resultam em
zero.

O E-stop lógico usa `/safety/estop` (`std_msgs/Bool`). Uma mensagem `true`
trava a saída; retornar a `false` não libera movimento. `/safety/reset`
(`std_srvs/Trigger`) só remove o latch quando a entrada está segura e não há
publisher externo em `/cmd_vel/safe`. `/safety/set_enabled`
(`std_srvs/SetBool`) permite desabilitação operacional, mas não limpa E-stop.

```bash
ros2 launch dgbot_safety safety.launch.py
ros2 topic echo /safety/status
ros2 service call /safety/reset std_srvs/srv/Trigger '{}'
```

Esta camada é software e não substitui E-stop físico, relé de segurança, CLP,
STO dos drives ou análise NR-12. O perfil real deverá exigir heartbeat do
intertravamento físico e só será criado após os gates industriais.
