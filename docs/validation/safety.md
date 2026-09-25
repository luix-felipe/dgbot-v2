# Validação da segurança lógica — Sprint 10

Escopo: DDS isolado, backend mock e Gazebo Harmonic. Não movimenta o AMR físico
e não certifica segurança industrial.

## Gates

O conjunto padrão verifica configuração, launches, dependências e autoridade
única de `/cmd_vel/safe`:

```bash
source /opt/ros/jazzy/setup.bash
colcon build --symlink-install
colcon test
colcon test-result --verbose
```

O gate DDS exercita arbitragem, rejeição de comandos inválidos, timeout,
E-stop latched, reset, habilitação operacional, publisher concorrente, reinício
e heartbeat obrigatório:

```bash
colcon build --symlink-install --cmake-args -DDGBOT_ENABLE_SAFETY_TESTS=ON
source install/setup.bash
export ROS_DOMAIN_ID=110
export DGBOT_VALIDATION_DIR="$PWD/log/validation/sprint10_dds"
python3 -m pytest -p no:cacheprovider -q -s \
  src/system/safety/validation/test_safety_runtime.py
```

O gate do drivetrain comprova a parada das rodas e da odometria no backend
mock diante de E-stop, perda da fonte e morte/reinício de `command_safety`:

```bash
colcon build --symlink-install \
  --cmake-args -DDGBOT_ENABLE_SAFETY_MOTION_TESTS=ON
source install/setup.bash
export ROS_DOMAIN_ID=111
export DGBOT_VALIDATION_DIR="$PWD/log/validation/sprint10_motion"
python3 -m pytest -p no:cacheprovider -q -s \
  src/robot/hardware/validation/test_safety_motion_runtime.py
```

Os validadores de movimento existentes passam agora por `/cmd_vel/test` e
pela autoridade final:

```bash
ros2 launch dgbot_hardware validate_motion.launch.py backend:=mock
ros2 launch dgbot_hardware validate_motion.launch.py backend:=sim
```

Use domínio DDS exclusivo. Os testes recusam um domínio ocupado e encerram
somente os processos que iniciaram. Logs e `summary.json` ficam no diretório
indicado por `DGBOT_VALIDATION_DIR`.

## Critérios

| Verificação | Aceite |
|---|---|
| Autoridade | exatamente um publisher de `/cmd_vel/safe` |
| Comando inválido/vencido | saída zero, sem reutilização |
| Timeout da fonte | zero em até 0,40 s de parede |
| E-stop lógico | trava; `false` não libera; reset explícito obrigatório |
| Perda do processo safety no mock | rodas/odom paradas em até 0,65 s |
| Reinício | zero até receber comando novo |
| `/clock` congelado com comandos ainda chegando | zero em até 0,60 s de parede |
| Fonte de teste | bloqueada por padrão |
| Heartbeat obrigatório | perda trava e impede reset enquanto stale |

O resultado executado e as limitações do host estão em
[Relatório da Sprint 10](sprint10-report.md).
