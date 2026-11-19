# DGBOT-V2

Workspace ROS 2 do robô móvel omnidirecional DGBOT.

O projeto foi reiniciado em 23 de julho de 2026. A base anterior foi removida
para que cada subsistema volte a ser implementado e validado em etapas. Somente
o URDF/XACRO existente e as malhas usadas por ele foram preservados.

## Plataforma-alvo

- Ubuntu 24.04
- ROS 2 Jazzy
- Gazebo Harmonic
- `colcon`

## Continuar no NUC

O destino informado é um NUC11TNHi7/Core i7-1165G7, 32 GB dual-channel;
o ambiente e o hardware ainda precisam ser conferidos no próprio destino.
Para retomar, comece por [AGENTS.md](AGENTS.md#retomada-no-nuc) e pelo
[ponto de passagem da migração](docs/development/installation.md#ponto-de-passagem-em-19112026).

Leve também as alterações locais e a documentação atual, não apenas um
clone da base histórica ou os binários do WSL. Os testes aprovados na origem
não dispensam reconstrução e validação no NUC. A próxima prioridade é
reproduzir os gates e investigar as três falhas simuladas pendentes,
sem iniciar integração ou movimento físicos.

## Estrutura

```text
src/
├── robot/
│   ├── description/     # dgbot_description
│   ├── sensors/         # dgbot_sensors
│   └── hardware/        # dgbot_hardware
├── system/
│   ├── bringup/         # dgbot_bringup
│   ├── safety/          # dgbot_safety
│   ├── interfaces/      # dgbot_interfaces
│   └── cloud/           # dgbot_cloud
└── autonomy/
    ├── localization/    # dgbot_localization
    └── navigation/      # dgbot_navigation
```

Os diretórios físicos agrupam responsabilidades. Os nomes dos pacotes ROS 2
continuam usando o prefixo `dgbot_`. `interfaces/` e `cloud/` são reservas;
ainda não contêm pacotes ROS 2.

## Estado atual

Resumo revisado em 19/11/2026; as datas e os escopos dos ensaios permanecem
nos respectivos relatórios, sem implicar nova execução nesta revisão.

- Infraestrutura inicial do repositório criada.
- `dgbot_description` independente de hardware, com XACRO e árvore validados.
- Launch de inspeção do modelo com `robot_state_publisher`, joint states e RViz.
- Simulação mínima no Gazebo Harmonic validada sem controle ou sensores ativos.
- `dgbot_hardware` com backends `mock` e `sim`, interfaces das quatro rodas e
  controlador Mecanum validados para o escopo da Sprint 4.
- `dgbot_sensors` com LiDAR, IMU, câmera RGB-D, bridges mínimos e composição
  completa com o backend de rodas validada no Gazebo Harmonic.
- `dgbot_localization` com EKF e autoridade exclusiva de odometria validados
  na Sprint 7; SLAM 2D, exportação e reload validados na Sprint 8 em simulação.
- `dgbot_navigation` com AMCL, Nav2 holonômico e missão simulada A → B → A,
  validado na Sprint 9 para simulação, sem carga e com 20 kg centrados.
- `dgbot_safety` com arbitragem, watchdog, E-stop lógico latched, diagnóstico
  e autoridade exclusiva de `/cmd_vel/safe`, validado na Sprint 10 em DDS,
  backend mock e Gazebo.
- `dgbot_bringup` centraliza os perfis, prontidão, habilitação e shutdown
  coordenado da Sprint 11.
- Sprint 12: monitor C++ Modbus TCP somente leitura e servidor de teste,
  sem mapa/aceite físico, escrita industrial ou autorização de movimento.
- Sprint 13: protótipo C++ `DgbotSystem` e cadeia safety → Mecanum → TCP
  validados offline com planta sintética loopback. Aprovação física de 13A,
  gates 13C–13E e supervisor real continuam pendentes. A
  [validação industrial](docs/validation/industrial.md#rastreabilidade--revisão-de-28102026)
  explicita a indisponibilidade dos logs temporários do ensaio histórico.
- Sprint 14 em execução parcial: OLEI LR-1BS5H e RealSense D455 informados;
  [monitor C++ e bancada offline](docs/validation/sensors.md) com fixtures e
  replay sintético. Manuais, versões/perfis, seleção da IMU e gates físicos
  continuam pendentes; nenhum driver físico ou calibração foi liberado.
- Interfaces próprias e cloud permanecem reservados.

A [Sprint 15](docs/sprints.md#sprint-15--localização-e-navegação-reais) tem
execução offline parcial: watchdog de aquisição, gate e cliente C++ com lease
de missão, testes de action e benchmark sintético NavFn/Lattice Omni.
[Procedimento e limites](docs/validation/autonomy.md). Execução física continua
condicionada aos gates de tração/sensores das Sprints 13 e 14.

A [revalidação local](docs/validation/autonomy.md#revalidação-local--consolidada-em-06112026)
corrigiu o timeout do harness de localização, sem afrouxar dinâmica ou safety.
Naquela rodada, build, testes estáticos/mock e movimento passaram. O gate
integrado ainda tem três reprovações na última rodada; o SLAM isolado posterior passou, mas
não substitui esse aceite. Portanto também há estabilidade simulada pendente,
não somente integrações físicas.

A [prioridade 2](docs/validation/autonomy.md#prioridade-2-antes-da-migração--06112026)
ampliou a bancada de autonomia para 24 casos aprovados. Uma reprovação na
recusa de commissioning motivou o
[reforço do preflight](docs/validation/bringup.md#recusa-de-commissioning-reforçada--06112026).
Na rodada posterior da correção, passaram 504 casos estáticos, 86 mock
principais e cinco de bringup. As reprovações anteriores permanecem nos
relatórios; esse aceite local não encerra o gate integrado Gazebo ou os físicos.

A [prioridade 3](docs/validation/autonomy.md#prioridade-3-antes-da-migração--06112026)
acrescentou gravador C++ passivo, campos de decisão do monitor e correlação
offline, sem alterar watchdogs. A entrega aprovou 541 estáticos e 91 mock
principais, mais cinco de bringup. Os harnesses estão preparados para capturar
as próximas falhas no host de simulação; não houve novo aceite Gazebo aqui.

A preparação pré-NUC acrescenta [replay C++ sintético em memória](docs/validation/localization.md#replay-sintético-em-memória--pré-nuc)
do núcleo EKF, sem DDS/GPU ou mudança dos YAMLs operacionais. Ele não substitui
o caminho ROS/TF nem encerra os gates de simulação ou hardware. A instalação,
reconstrução e ordem dos ensaios no destino estão no
[roteiro de migração para o NUC](docs/development/installation.md#migração-do-dgbot-para-o-nuc).

A [regressão local de 19/11](docs/validation/autonomy.md#regressão-local-antes-do-nuc--consolidada-em-19112026)
aprovou build do zero dos sete pacotes, 620 estáticos e 91 mock principais,
mais cinco casos de bringup, em overlay isolado. Foi corrigida a descoberta
de pacotes do runner para considerar só `src/`, preservando as evidências.
Não houve novo gate Gazebo, acesso ao NUC ou liberação de hardware físico.

As dimensões e extrínsecas atuais formam um baseline de software derivado do
CAD. A calibração contra o AMR físico continua obrigatória antes da tração real.
`real`, `hybrid` e o perfil de sensores físicos continuam bloqueados; êxito
offline/simulado não comprova permissivos, encoders ou parada física.

## Instalação em outra máquina

Ubuntu 24.04/noble, amd64 ou arm64, nativo ou WSL2:

```bash
bash scripts/install.sh --dry-run
bash scripts/install.sh --install
bash scripts/install.sh --check
# Opcional: acrescentar dependências específicas deste workspace.
bash scripts/install.sh --install --workspace "$PWD"
```

O arquivo `install.sh` pode ser copiado sozinho: não depende deste repositório
nem de clone GitHub. Prepara Jazzy/RViz, Gazebo Harmonic, ros2_control, Nav2,
SLAM Toolbox, EKF e ferramentas de desenvolvimento. Só lê `package.xml` com
`--workspace` explícito; os atalhos Make de instalação já passam esta opção.
Solicita confirmação/sudo, não inicia o robô nem compila automaticamente.
Outros sistemas são recusados. Preparação do WSL, opções, logs e limites:
[guia de instalação](docs/development/installation.md).

## Atalhos com Make

Orientações para agentes estão em [AGENTS.md](AGENTS.md). A separação entre
dependências ROS e o [requirements.txt](requirements.txt) está descrita em
[dependências Python e ROS](docs/development/conventions.md#dependências-python-e-ros).

O [Makefile](Makefile) organiza os comandos por etapas, com ajuda gerada pelas
descrições dos alvos. `make` sozinho mostra a ajuda, sem iniciar testes ou robô.

```bash
make help
make doctor
make build
make test
make sim GUI=false HEADLESS=true RVIZ=false
```

O ambiente Jazzy e o overlay são carregados em cada execução; não é necessário
executar `source` antes dos atalhos. Para compilar um pacote e suas dependências:

```bash
make build PACKAGES=dgbot_sensors
make test PACKAGES=dgbot_sensors
make -n navigation  # Apenas mostra a receita, sem executá-la.
```

Também estão disponíveis `description`, `base`, `localization`, `slam`,
`navigation`, `mission`, `commissioning`, `status`, `health` e `shutdown`.
Somente `mission` solicita a missão automática, exclusivamente no Gazebo.
`commissioning` é sempre sintético; `real`, `hybrid` e `real-sensors` continuam
bloqueados. A instalação só ocorre pelo alvo explícito `install-deps`, nunca
como efeito de build/teste. Não há atalhos de armamento/reset ou limpeza
destrutiva. CI, variáveis e limites estão nas
[convenções de desenvolvimento](docs/development/conventions.md#atalhos-do-workspace-com-make).

Sensores sem hardware: `ROS_DOMAIN_ID=191 make sensors-offline` inicia somente
o monitor passivo; sem dados ele fica inválido. `sensors-replay BAG=...` aceita
apenas bags sintéticos identificados, em domínio exclusivo, não bags físicos
nem comandos. Procedimento: [validação de sensores](docs/validation/sensors.md).

`ROS_DOMAIN_ID=192 make autonomy-offline` inicia somente gate desabilitado e
cliente de missão IDLE no namespace `/autonomy/offline`; não inicia Nav2,
servidor de fixture, fontes de medição ou missão automática. Sem fixtures,
prontidão falsa é o comportamento esperado. Não acessa atuadores.

## Uso básico sem Make

```bash
source /opt/ros/jazzy/setup.bash
colcon list --base-paths src
colcon build --base-paths src --symlink-install
source install/setup.bash
```

Os pontos de entrada integrados são do `dgbot_bringup`. Escolha um perfil:

```bash
ros2 launch dgbot_bringup description.launch.py
ros2 launch dgbot_bringup base.launch.py backend:=mock
ros2 launch dgbot_bringup sim.launch.py
ros2 launch dgbot_bringup localization.launch.py
ros2 launch dgbot_bringup slam.launch.py
ros2 launch dgbot_bringup navigation.launch.py
```

Para a bancada industrial **sintética**, sem controladores ou Gazebo:

```bash
ros2 launch dgbot_bringup commissioning.launch.py
```

Dependências nativas da bancada industrial: `libmodbus-dev` e `libyaml-cpp-dev`.
Procedimento e pendências físicas: [validação industrial](docs/validation/industrial.md).

O supervisor habilita comandos somente após prontidão. Para encerrar em ordem:

```bash
ros2 service call /system/health std_srvs/srv/Trigger '{}'
ros2 service call /system/shutdown std_srvs/srv/Trigger '{}'
```

Argumentos, perfis disponíveis e recuperação após falha:
[bringup e perfis](docs/architecture/bringup.md). Os launches de domínio abaixo
continuam disponíveis para inspeção e ensaios específicos.

Para iniciar apenas o servidor da simulação mínima:

```bash
ros2 launch dgbot_description simulation.launch.py headless:=true gui:=false
```

O perfil atual publica somente a descrição/TF e faz bridge de `/clock`. Ainda
não há controle ou sensores nesse launch mínimo.

Para executar o modelo completo com rodas e sensores simulados:

```bash
ros2 launch dgbot_sensors sim_sensors.launch.py headless:=true gui:=false
```

Esse perfil expõe `/scan`, `/imu/data`, streams RGB-D, `/joint_states` e
`/odom/raw`. Ele não acessa hardware real nem inicia uma fonte de movimento.

Para abrir o cenário industrial completo no Gazebo e observar o robô, sensores,
TF e odometria no RViz:

```bash
ros2 launch dgbot_sensors factory_sim.launch.py
```

O launch já abre as duas interfaces; não é necessário iniciar outro perfil em
paralelo.

Para mapear com LiDAR e odometria fundida (dependências SLAM/EKF necessárias):

```bash
ros2 launch dgbot_localization mapping_sim.launch.py
```

Esse perfil já inclui o cenário da fábrica inteira; o mapa aprovado cobre
somente a região observada no ensaio. A Sprint 8 está concluída para simulação;
salvamento, reload e gate estão em
[validação do mapeamento](docs/validation/mapping.md).

Para carregar apenas o mapa versionado, com o perfil de mapeamento encerrado:

```bash
ros2 launch dgbot_localization saved_map.launch.py \
  map:="$PWD/maps/factory_floor/sim-v001/map.yaml"
```

Isso não localiza nem movimenta o robô. O mapa é exclusivo da simulação.

Para navegação com o mapa aprovado, AMCL e Nav2 holonômico:

```bash
ros2 launch dgbot_navigation navigation_sim.launch.py
# Perfil alternativo: inicia movimento automático apenas no Gazebo.
ros2 launch dgbot_navigation mission_sim.launch.py
```

Executar apenas um perfil completo por vez. A missão espera prontidão, executa
A → B → A e desabilita os comandos ao terminar. Critérios, limites e comandos:
[validação da navegação](docs/validation/navigation.md).

Para executar somente a autoridade lógica de comando:

```bash
ros2 launch dgbot_safety safety.launch.py
```

Arquitetura, API e testes estão em
[segurança lógica](docs/architecture/safety.md) e
[validação da Sprint 10](docs/validation/safety.md).

## Documentação

- [Índice da documentação](docs/README.md)
- [Arquitetura do workspace](docs/architecture/workspace.md)
- [Backends de movimento e controlador Mecanum](docs/architecture/backends.md)
- [Modelo e perfil de sensores](docs/architecture/sensors.md)
- [Segurança lógica e autoridade de comando](docs/architecture/safety.md)
- [Convenções de desenvolvimento e CI](docs/development/conventions.md)
- [Testes e validação do modelo, rodas e sensores](docs/validation/model-sensors.md)
- [Contratos de arquitetura ROS 2](docs/contracts.md)
- [Hardware físico do AMR](docs/hardware.md)
- [Planejamento das sprints](docs/sprints.md)
- [Referências técnicas](docs/references.md)

## Segurança

A Sprint 10 implementa somente a camada lógica. Nenhum comando deste
repositório está autorizado a movimentar o robô real enquanto E-stop físico,
CLP/relé, STO, limites dos acionamentos e gates industriais não estiverem
implementados e validados.
