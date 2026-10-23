# dgbot_bringup

Entradas integradas: `description.launch.py`, `base.launch.py`, `sim.launch.py`,
`localization.launch.py`, `slam.launch.py` e `navigation.launch.py`.
`base` aceita `backend:=mock` ou `sim`; os demais perfis simulados exigem `sim`.
Descrição usa `mock` apenas como perfil de relógio/política, sem atuadores.

```bash
ros2 launch dgbot_bringup base.launch.py backend:=mock
ros2 launch dgbot_bringup navigation.launch.py
ros2 service call /system/health std_srvs/srv/Trigger '{}'
ros2 service call /system/shutdown std_srvs/srv/Trigger '{}'
```

O supervisor C++ habilita o safety somente após prontidão. Perda de saúde
inibe movimento e exige `/system/arm` após recuperação. O shutdown coordenado
desabilita navegação/safety, confirma rodas/odom zero, desativa drive e
broadcaster e encerra os processos. `Ctrl+C` segue o encerramento padrão do
ROS launch e os watchdogs independentes; para observar a sequência completa,
use `/system/shutdown` antes de fechar o terminal.

Políticas por backend: `config/mock.yaml` e `config/sim.yaml`. Perfis `real` e
`hybrid` são rejeitados antes de iniciar processos. Apenas um perfil completo
por domínio DDS. Arquitetura e aceite ficam em `docs/architecture/bringup.md`
e `docs/validation/bringup.md`, na raiz do repositório.

`commissioning.launch.py` é uma entrada separada da Sprint 12: compõe apenas
o monitor industrial somente leitura e, por padrão, o servidor TCP sintético.
Não inicia `system_supervisor`, não publica `system/ready` e não arma safety
ou controladores. Veja `docs/validation/industrial.md` na raiz.
