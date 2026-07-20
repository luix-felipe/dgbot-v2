# DGBOT-V2

Workspace ROS 2 Jazzy para desenvolvimento do DGBOT, um AMR industrial com
base Mecanum. Esta copia de trabalho separa a refatoracao do repositorio legado
em `/home/luixf/dgbot`.

## Comece Aqui

Na raiz do workspace:

```bash
./tools/ws.bash doctor
```

O diagnostico e somente leitura. Ele mostra a branch, os oito pacotes locais e
as dependencias disponiveis para os perfis `base`, `sim`, sensores reais e
controle.

Quando as dependencias estiverem instaladas:

```bash
./tools/ws.bash build
source install/setup.bash
./tools/ws.bash test
```

Para regenerar o mapa visual da arquitetura:

```bash
./tools/ws.bash diagram
```

Para verificar os links locais da documentação:

```bash
./tools/ws.bash docs
```

## Dependencias do Sistema

O workspace espera Ubuntu 24.04 e ROS 2 Jazzy. A instalacao deve ser feita com
`rosdep`, fora do script de desenvolvimento, porque modifica o sistema:

```bash
sudo apt install python3-rosdep
sudo rosdep init        # apenas na primeira configuracao da maquina
rosdep update
rosdep install --from-paths src --ignore-src --rosdistro jazzy -r -y
```

Execute novamente `./tools/ws.bash doctor` depois da instalacao. O perfil de
simulacao requer, entre outros, Nav2, SLAM Toolbox, robot_localization e
`ros_gz`; o desenvolvimento de controle requer `ros2_control` e o controller
Mecanum. A RealSense usa o pacote externo `realsense2_camera`.

## Entradas de Execucao

### Simulacao

```bash
source /opt/ros/jazzy/setup.bash
source install/setup.bash
ros2 launch dgbot_bringup sim.launch.py
```

Esse perfil compoe Gazebo Harmonic, description, bridge, EKF, SLAM Toolbox,
Nav2 e RViz.

### Bancada de Sensores Reais

```bash
source /opt/ros/jazzy/setup.bash
source install/setup.bash
ros2 launch dgbot_bringup real_sensors.launch.py
```

Esse perfil sobe apenas TF/chassi, LiDAR OLEI, RealSense e RViz. Ele nao aciona
tracao, `ros2_control`, Modbus ou CANopen.

Nao existe ainda um `real.launch.py` completo. Nenhum atuador fisico deve ser
acionado antes de existir uma cadeia validada `comando -> safety -> hardware`,
E-stop fisico e fail-safe no CLP.

## Estrutura

```text
dgbot-v2/
├── src/
│   ├── dgbot_bringup/       # composicao dos perfis
│   ├── dgbot_description/   # URDF/Xacro, meshes, worlds e RViz
│   ├── dgbot_sensors/       # OLEI e wrapper da RealSense
│   ├── dgbot_localization/  # configuracoes de EKF e SLAM
│   ├── dgbot_navigation/    # wrapper e parametros do Nav2
│   ├── dgbot_hardware/      # SystemInterface mock; integracao real futura
│   ├── dgbot_safety/        # watchdog prototipo
│   └── dgbot_interfaces/    # contratos customizados ainda vazios
├── docs/                    # arquitetura, commissioning e validacoes
├── maps/                    # mapas historicos salvos pelo SLAM
├── tools/                   # comandos repetiveis do workspace
└── build/, install/, log/   # artefatos locais ignorados pelo Git
```

## Documentacao Essencial

- [Mapa visual da arquitetura](docs/architecture/amr_architecture_map.md)
- [Contratos de topicos, TF e protocolos](docs/architecture/interface_contracts.md)
- [Arquitetura dos perfis](docs/architecture/overview.md)
- [Status vivo do workspace](docs/status.md)
- [Roadmap vivo da refatoracao](docs/roadmap.md)
- [Fluxo de desenvolvimento](docs/development/README.md)
- [Comandos Linux e ROS 2 para teste e debug](docs/development/terminal_reference.md)
- [Status tecnico registrado](docs/project_status_2026-06-01.md)
- [Bringup dos sensores reais](docs/commissioning/real_sensors_bringup.md)
- [Indice completo da documentacao](docs/README.md)

## Regras de Trabalho

- Trabalhar nesta copia e na branch `refactor/architecture-v2`; nao editar o
  repositorio legado.
- Usar `dgbot_bringup` como entrada de execucao. Pacotes de description,
  sensores, localizacao e navegacao nao devem virar orquestradores gerais.
- Informar explicitamente o perfil e a fonte de tempo, sensores, odometria e
  TF. Configuracao `sim` nao deve entrar implicitamente em `real`.
- Nao commitar `build/`, `install/`, `log/` ou caches locais.
- Registrar decisoes arquiteturais e evidencias de validacao em `docs/`.
- Guardar bags, relatorios TF e logs temporarios em `artifacts/`, que e
  ignorado pelo Git.
- Manter Modbus, CANopen e tracao real como planejados enquanto nao houver
  codigo, mapa de registradores e procedimento seguro validados.

## Estado Conhecido Antes do Primeiro Build

- A declaracao de licenca dos pacotes ainda precisa de uma decisao do projeto;
  os manifests mantem o marcador `TODO` para nao presumir uma licenca.
- O ambiente atual pode nao conter todas as dependencias externas. Use o
  comando `doctor` antes de interpretar uma falha como defeito do codigo.
- `build/`, `install/` e `log/` podem conter resultados antigos; o codigo-fonte
  versionado continua em `src/`.
- Em sandboxes sem rede, `ament_xmllint` pode falhar ao buscar o schema remoto
  `package_format3.xsd`. Isso e diferente de XML malformado; a checagem local
  pode ser feita com `xmllint --noout src/*/package.xml`.
