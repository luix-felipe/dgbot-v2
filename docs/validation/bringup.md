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

## Recusa de commissioning reforçada — 06/11/2026

Motivação: na [prioridade 2 de preparação](autonomy.md#prioridade-2-antes-da-migração--06112026),
o teste mock de grafo ocupado pelo monitor não bloqueou o bringup. Os logs
mostraram `controller_manager` e `READY mode=base backend=mock`, não apenas
um encerramento lento após recusa. A repetição isolada também reprovou;
esses registros continuam preservados, sem transformar o ensaio em aprovado.

O preflight agora consulta continuamente durante a janela existente de três
segundos e recusa na primeira observação incompatível. Combina nomes de nós,
publicadores críticos, metadados de quem publica `/diagnostics` e disponibilidade
real do servidor `/hardware/plc/health`. Este último cobre monitor renomeado
ou ainda ausente da lista de nós. Usa `service_is_ready()`, **não chama** o
serviço nem abre conexão industrial. Contexto recebe domínio explícito; domínio
divergente, socket indisponível e descoberta sem o próprio nó são recusados.
`ExitStack` cobre o encerramento de recursos em falhas parciais.

O log `DGBOT preflight: {...}` registra domínios, estado, nomes observados e
conflitos. Na consulta DDS local corrigida, foi observada a lista contendo só
o próprio preflight, enquanto a disponibilidade do servidor já permitia
recusar a composição. Isso demonstra que consultar somente os nomes não é
uma verificação suficiente. **Não estabelece a causa histórica exata** das
rodadas sem esse registro; o motivo de a lista não mostrar o monitor ainda
não foi isolado. Não foi ampliado o prazo, removida validação ou liberado
perfil físico para aprovar testes.

Uma implementação intermediária tentou usar a lista global de serviços.
A prova adicional mostrou falso positivo com cliente sem servidor; essa
condição foi substituída por disponibilidade real do servidor. A rodada
`artifacts/ci/results/mock.a0nz7nsl/` foi interrompida antes da alteração das
fontes (`exit_code=143`, `source_changes=[]`), não aprovada. A rodada estática
anterior `static.1twepfou` validou a versão intermediária, não a final.

Verificações dirigidas:

- 29 casos unitários de preflight, sem sockets DDS: autoridades por nome,
  tópicos, metadados de publisher, servidor com nome divergente, cliente sem
  servidor, observação transitória, grafo limpo, domínio errado, socket negado
  e cleanup em inicialização parcial/falha de descoberta.
- O teste industrial passa a verificar monitores normal e renomeado, snapshot
  `occupied`, domínio correto e **nenhuma** linha `process started with pid`.
- Consulta DDS local em domínio 231: cliente sozinho aceito; depois servidor
  inerte no mesmo nome recusado; nenhum backend ou pedido de serviço iniciado.
  Resultado observado no terminal; logs ROS ficam em
  `artifacts/preflight-client-server-corrected/ros/`, não em um relatório JUnit.

### Aceite local da correção

| Comando/escopo final | Resultado observado | Artefatos |
|---|---|---|
| `make ci-build` | Sete pacotes aprovados | `artifacts/ci/results/build.2e53f_zl/` |
| `make ci-static` | **504 casos**, zero erros/falhas/skips: 409 dos pacotes + 95 de ferramentas | `artifacts/ci/results/static.akzh72s0/` |
| `make ci-mock` — principais | **86 casos**, zero erros/falhas/skips, incluindo 17 industriais e 24 de autonomia | `artifacts/ci/results/mock.vt225gzx/xml/` e `test-results.log` |
| `make ci-mock` — bringup separado | **Cinco casos aprovados**, cinco de simulação fora da seleção | `artifacts/ci/results/mock.vt225gzx/bringup.xml` e `bringup.log` |
| Teste dirigido final dos dois nomes de monitor | Dois casos aprovados em 12,91 s | `artifacts/preflight-final-targeted.clPU8a/industrial.xml` |

Os 29 unitários de preflight estão incluídos nos 504; os 17 industriais e
24 de autonomia estão incluídos nos 86. Não somar wrappers CTest ou rodadas
repetidas como casos diferentes. Os três resultados de CI têm `exit_code=0`,
`source_changes=[]` e static/mock apontam para o build acima. Atualizações
finais deste relatório ocorreram após encerrar os gates.

Nos dois casos industriais da rodada completa, o snapshot registrou
`state=occupied`, domínio correto e `/hardware/plc/health` disponível mesmo
sem o monitor na lista de nós. Não houve início de processos de backend;
os summaries confirmam encerramento de todos os processos próprios. Uma
mera presença de cliente não reproduziu essa disponibilidade no teste DDS
separado. Disponibilidade do servidor não significa saúde do monitor, resposta
positiva de health ou autorização de movimento; a recusa independe dessas
condições.

Versões registradas por tentativa: `ros-jazzy-rclpy
7.1.12-1noble.20260912.162354` e `ros-jazzy-rmw-fastrtps-cpp
8.4.4-1noble.20260911.100940`. APIs conferidas nos pacotes Jazzy instalados.
Sintaxe Python, links/âncoras locais e `git diff --check` verificados. Nenhuma
dependência foi instalada, e não houve CI remota ou Gazebo nesta etapa.

As três repetições provisórias em `artifacts/preflight-regression.*/` precedem
a correção cliente/servidor e não aprovam a versão final. Uma delas registrou
1349,700 s de duração de suíte, embora os dois casos somem 11,733 s. A causa
dessa diferença temporal não foi estabelecida; não é benchmark ou evidência
de prazo máximo de descoberta. Preservar a anomalia, sem ajustar watchdogs.

Locks/descoberta são cooperativos. Peers invisíveis ou iniciados após o
preflight permanecem fora dessa prova; não há aceite de isolamento físico,
parada do AMR, segurança certificada ou estabilidade Gazebo nesta correção.
