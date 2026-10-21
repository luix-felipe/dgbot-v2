# Validação do bringup — Sprint 11

## Uso

```bash
source /opt/ros/jazzy/setup.bash
colcon build --symlink-install
source install/setup.bash

ros2 launch dgbot_bringup description.launch.py
ros2 launch dgbot_bringup base.launch.py backend:=mock
ros2 launch dgbot_bringup base.launch.py backend:=sim
ros2 launch dgbot_bringup sim.launch.py
ros2 launch dgbot_bringup localization.launch.py
ros2 launch dgbot_bringup slam.launch.py
ros2 launch dgbot_bringup navigation.launch.py
```

Os comandos acima são alternativas: execute somente um perfil completo por
domínio DDS. Use `gui:=false headless:=true launch_rviz:=false` para ensaios
sem janelas. O Gazebo dos sensores ainda requer renderização, mesmo headless.
`headless:=true` seleciona EGL (`--headless-rendering`); `gui:=false` sozinho
usa somente o servidor, mas preserva o renderizador padrão.

No WSL deste desenvolvimento, `glxinfo -B` indicou `llvmpipe` sem aceleração.
`GALLIUM_DRIVER=d3d12 glxinfo -B` confirmou a GPU AMD; o log Ogre confirmou
`GL_RENDERER = D3D12 (AMD Radeon (TM) Graphics)` também no Gazebo/EGL. Para
esse ambiente, prefixe o launch ou os testes com `GALLIUM_DRIVER=d3d12`.
Não force esse driver em Linux nativo ou em hosts sem D3D12. A seleção é local
ao comando, não uma configuração global do repositório.

Sem aceleração, foram medidas pausas reais de `/clock` maiores que o watchdog
de `0,35 s`: o sistema deve inibir a saída e exigir recuperação/armamento,
nunca aumentar silenciosamente o limite para fazer a missão passar. Os
sensores e seus parâmetros permanecem inalterados. Referências:
[EGL/headless do Gazebo Harmonic](https://gazebosim.org/api/sim/8/headless_rendering.html)
e [variáveis de driver do Mesa](https://docs.mesa3d.org/envvars.html).

```bash
ros2 topic echo /system/ready --once
ros2 topic echo /system/diagnostics
ros2 service call /system/health std_srvs/srv/Trigger '{}'
# Somente depois de recuperar a causa de uma inibição:
ros2 service call /system/arm std_srvs/srv/Trigger '{}'
# Encerramento coordenado; aguardar término do launch:
ros2 service call /system/shutdown std_srvs/srv/Trigger '{}'
```

Para movimento automático exclusivo do simulador:

```bash
ros2 launch dgbot_bringup navigation.launch.py run_mission:=true
```

## Critérios de aceite

- Todos os sete pares modo/backend implementados chegam a ready com a
  autoridade correta e encerram pelo serviço em ordem verificável.
- Falta de dependência, política inválida e backend não implementado falham
  antes de iniciar o robô; um segundo perfil em grafo ocupado é recusado.
- Safety inicia desabilitado. Partida incompleta nunca arma a saída.
- E-stop inibe o sistema; recuperação exige reset do safety e armamento
  explícito do bringup.
- Encerramento durante movimento confirma parada antes de desativar o drive,
  depois o broadcaster e finalmente os processos.
- A regressão integral do Nav2 executa A -> B -> A com 0 e 20 kg e os cenários
  de falha através do novo ponto de entrada.

## Reprodução

```bash
colcon test
colcon test-result --verbose
export DGBOT_VALIDATION_DIR="$PWD/log/validation/sprint11_profiles"
PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -p no:cacheprovider -q -s -x \
  src/system/bringup/validation/test_bringup_runtime.py

export DGBOT_VALIDATION_DIR="$PWD/log/validation/sprint11_navigation"
DGBOT_USE_BRINGUP=true PYTHONDONTWRITEBYTECODE=1 \
  python3 -m pytest -p no:cacheprovider -q -s -x \
  src/autonomy/navigation/validation/test_navigation_runtime.py
```

Os gates dinâmicos são opt-in. `DGBOT_ENABLE_BRINGUP_TESTS=ON` registra o
primeiro no CTest; exige DDS/Gazebo e domínio exclusivo. Os runners preservam
logs e JSON por cenário e encerram seus próprios processos.

Arquitetura: [bringup](../architecture/bringup.md). Resultado executado:
[relatório da Sprint 11](sprint11-report.md).
