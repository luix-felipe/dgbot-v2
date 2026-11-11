# Ambiente ROS 2 independente e instalação do workspace

O [instalador](../../scripts/install.sh) é um **arquivo autônomo**: copie somente
`install.sh` para outra máquina e execute com Bash. Não precisa de clone,
GitHub do DGBOT, `.git`, `src/`, `package.xml`, Makefile, requirements ou
arquivos ao lado do script. Prepara um ambiente amplo de desenvolvimento e
simulação ROS 2, independente de qualquer robô. Não instala todos os pacotes
existentes do ecossistema nem configura uma aplicação pronta.

Suporte: **Ubuntu 24.04/noble, amd64 ou arm64**, nativo ou dentro do **WSL2**.
É independente de usuário, diretório, modelo de CPU/GPU e endereço de rede.
“Genérico” não significa multiplataforma: Debian, Mint, outras
versões Ubuntu, WSL1, macOS e execução direta em Windows são recusados.
Não instala o sistema operacional nem migra build/overlay da outra máquina.

## Ubuntu nativo e WSL2

No Linux, comece com Ubuntu 24.04 atualizado, usuário comum com sudo, rede e
espaço disponível. No Windows, primeiro prepare o WSL manualmente no PowerShell
de administrador, conforme a [documentação Microsoft](https://learn.microsoft.com/en-us/windows/wsl/install):

```powershell
wsl --list --online
wsl --install -d Ubuntu-24.04
wsl --update
wsl --list --verbose
```

Confirme a distribuição Ubuntu 24.04 e a coluna VERSION igual a 2. Se já
existir, não precisa reinstalar; use o nome mostrado na sua listagem. Reinício
ou conversão de uma distribuição existente são ações do operador, não do
script. Abra o Ubuntu e conclua a criação de usuário/senha.

Para janelas RViz/Gazebo no WSL, prepare WSLg e o driver gráfico no Windows
seguindo [GUI no WSL](https://learn.microsoft.com/en-us/windows/wsl/tutorials/gui-apps).
Não instalar driver Linux de GPU dentro do WSL como tentativa de habilitar a
vGPU. O script apenas avisa se DISPLAY/Wayland não estiverem indicados; não
testa OpenGL nem escolhe driver/renderizador. WSLg não é requisito para build.

Coloque o script em um diretório do **filesystem Linux**, preferencialmente
fora de `/mnt/c` e `/mnt/d`. Desative Conda/venv e abra terminal sem outra
distribuição ROS carregada. A instalação precisa de internet para apt,
cache rosdep e bootstrap oficial hospedado no GitHub; não precisa acessar o
repositório do DGBOT. O script não baixa/clona/cria um workspace.

## Conferir, planejar e instalar

Em qualquer diretório, tendo apenas o arquivo `install.sh`, os mesmos comandos
valem para nativo e WSL2:

```bash
# Funcionam com Bash antes de instalar make/ROS.
bash install.sh --dry-run
bash install.sh --install
bash install.sh --check
```

Sem argumentos, o modo é `--check`. Check e dry-run não usam rede, sudo,
download ou escrita em disco pelo instalador. Check consulta dpkg, ferramentas,
Python do sistema; só consulta dependências de projeto via `rosdep check`
se `--workspace` for informado, sem renovar cache nem iniciar nós/DDS.
Pode falhar em uma máquina nova: isso sinaliza preparação pendente, não inicia
instalação automaticamente. Dry-run mostra o plano, não resolve antecipadamente
todas as transações apt/rosdep nem calcula disco necessário.

`--install` mostra o plano e exige digitar `INSTALAR`; só depois cria evidência
local e solicita sudo. Não execute `sudo bash scripts/install.sh`: o instalador
recusa root para manter cache rosdep e arquivos sob o usuário correto.
Para confirmação não interativa, após revisar o plano:

```bash
bash install.sh --install --yes
```

Essa opção dispensa apenas a confirmação textual, **não** a autenticação sudo.
Nenhuma pasta próxima ao script ou ao diretório atual é tratada como projeto
implicitamente. Logs têm destino configurável, sem depender da posição do
script:

```bash
bash install.sh --install --log-dir ./artifacts/minha-instalacao
```

## Dependências opcionais de qualquer workspace

Para acrescentar dependências de um projeto, informe explicitamente a raiz
dele. Deve existir `src/` com pelo menos um `package.xml`, inclusive em
subdiretórios. A pasta não precisa ser um checkout Git ou se chamar DGBOT:

```bash
bash install.sh --dry-run --workspace /caminho/ros2_ws
bash install.sh --install --workspace /caminho/ros2_ws
bash install.sh --check --workspace /caminho/ros2_ws
```

Só essa opção habilita `rosdep install/check --from-paths <workspace>/src`.
Workspace inexistente, src ausente ou sem manifestos são recusados antes de
instalar/criar logs. Não se cria `src/` automaticamente para mascarar erro.
Não transporte `build/`, `install/`, `log/` ou `.venv/` de outra máquina:
recompile as fontes no destino depois da instalação.

Dentro do DGBOT, os atalhos Make passam a raiz e o diretório de logs
explicitamente, preservando a preparação específica do projeto:

```bash
make install-plan
make install-deps
make install-check
# Alternativa explícita à confirmação textual:
make install-deps INSTALL_YES=true
```

Não há instalação implícita em `make build`, `make test`, `make doctor` ou CI
local. O workflow remoto continua preparando seu container separadamente.
Com `--workspace`, o instalador compartilha o lock cooperativo de build/test
local. Há também lock no diretório de logs, inclusive no modo independente.
Não execute CI ou provisionamento concorrente por outras cópias/diretórios
de logs; não é um lock global de toda a máquina. Os locks apt continuam
aplicáveis. `.NOTPARALLEL` conserva a execução serial dos alvos com `make -j`.

## O que é preparado

1. Índices apt, ferramentas de bootstrap e Ubuntu Universe.
2. Repositório ROS pelo pacote oficial `ros2-apt-source`, caso ausente.
3. ROS 2 Jazzy Desktop (incluindo RViz), `ros-dev-tools`, ferramentas
   C++/colcon/rosdep/Python, XACRO e GUI de joint states. Gazebo Harmonic via
   `ros-jazzy-ros-gz`, `ros2_control`, coleção `ros2_controllers` e
   `gz_ros2_control`; Nav2/bringup, SLAM Toolbox e robot_localization/EKF.
   Inclui bibliotecas Mesa/EGL, `mesa-utils` e Xvfb/xauth para ferramentas
   gráficas/headless; não instala driver proprietário nem configura vGPU.
4. `rosdep init` apenas quando necessário, `rosdep update --rosdistro jazzy`
   como usuário. Só com `--workspace`, instalar dependências adicionais de
   seus `package.xml`, como bibliotecas específicas do projeto e testes.
   Sem workspace, não há `rosdep install/check` de nenhum projeto.
5. Conferência final e registro de versões dpkg, sem build ou runtime.

O par Jazzy/Harmonic usa os vendor packages do repositório ROS, conforme a
[recomendação Gazebo](https://gazebosim.org/docs/harmonic/ros_installation/).
Não é adicionado o repositório OSRF nem misturado Gazebo Classic, Ionic ou
outra distribuição ROS. A existência de instalação Gazebo de outra origem
não é corrigida automaticamente; conflitos apt precisam ser revisados.
Os metapacotes de controle seguem o
[procedimento oficial ros2_control Jazzy](https://control.ros.org/jazzy/doc/getting_started/getting_started.html).
Jazzy é uma escolha explícita deste instalador, não detecção automática da
distribuição ROS mais recente. Não há migração de distro ou pacote de driver
específico do DGBOT no modo independente.

O bootstrap adapta o procedimento da
[instalação oficial Jazzy](https://docs.ros.org/en/jazzy/Installation/Ubuntu-Install-Debs.html),
cuja [fonte oficial](https://github.com/ros2/ros2_documentation/blob/jazzy/source/Installation/_Apt-Repositories.rst)
descreve `ros2-apt-source`. Não há código externo de driver copiado.
Foi fixada a [release 1.3.0](https://github.com/ros-infrastructure/ros-apt-source/releases/tag/1.3.0),
arquivo `ros2-apt-source_1.3.0.noble_all.deb`, SHA-256:

```text
f31d84adf5054c7d60ded0e82c0f776a77ea33af53d08f40b9ad7c94cca55296
```

O digest é conferido antes de `dpkg -i`; não se executa script obtido por pipe.
Uma instalação existente do pacote oficial é reutilizada, sem downgrade para
o bootstrap fixado. Se houver fonte ROS legada sem esse pacote, o script
recusa a instalação **antes de alterações**: o operador deve revisar/migrar
a configuração, não removê-la às cegas. Comentários não contam como fonte ativa.
Falha em apt, TLS, checksum, sudo ou rosdep encerra o procedimento; não existe
fallback de versão, uso de cache ROS de outra distro ou aceite incompleto.

As bibliotecas Python auxiliares vêm de apt, compatíveis com o baseline do
Ubuntu/Jazzy e o [requirements.txt](../../requirements.txt) deste projeto,
que **não é lido ou necessário** pelo script. Não há pip global, sudo pip ou
`--break-system-packages`. Rosdep recebe `--as-root pip:false`, e
`PIP_REQUIRE_VIRTUALENV=true` bloqueia uma eventual tentativa pip fora de venv
(venv ativo já é recusado na entrada). Não há fallback pip para passar o gate.
`C.UTF-8` e o underlay são carregados só no processo
do instalador, sem editar `.bashrc`, preferências de idioma ou terminal pai.
O script não faz upgrade geral do sistema; conflitos causados por fontes
Ubuntu incompletas/antigas devem ser revisados com o administrador. A resolução
apt/rosdep pode instalar/atualizar dependências necessárias; não há autoremove,
limpeza de workspace ou rollback automático.

## Depois da instalação

Para usar a CLI ROS manualmente, em cada terminal:

```bash
source /opt/ros/jazzy/setup.bash
```

Se também estiver preparando o DGBOT, já com suas fontes e dependências
opcionais resolvidas, execute separadamente na raiz do projeto:

```bash
make doctor
make test-tools
make build
make test
# Overlay separado de CI, quando for executar os gates mais amplos:
DGBOT_CI_WORKERS=2 make ci-build
make ci-static
```

Não é necessário adicionar `source` à configuração do shell para usar Make.
Para comandos ROS manuais, carregue `/opt/ros/jazzy/setup.bash` e o overlay
local após compilá-lo. Preparação aprovada não comprova desempenho gráfico,
isolamento DDS ou estabilidade da simulação; siga os gates existentes em
[convenções de desenvolvimento](conventions.md#ci-e-regressão-reproduzível).
No WSL, tamanho de memória/CPU da VM e renderização são decisões locais,
não valores fixados no instalador. Não há promessa de simulação em tempo
real para toda máquina compatível.

O script **não** configura USB, regras udev próprias, CAN, CLP, relés,
sensores físicos, firmware, serviços de inicialização automática, IPs,
credenciais, firewall ou permissivos. Também não inicia Gazebo, publishers,
serviços ROS, comandos de movimento, build ou testes automaticamente.
Perfis físicos continuam bloqueados e os gates existentes permanecem pendentes.

## Evidências e limites da verificação

Cada tentativa de instalação confirmada guarda `install.log`, `platform.txt`,
`exit-code.txt` e, em sucesso, `packages.tsv` no diretório único
`artifacts/ros2-install/run.XXXXXX/`, relativo ao diretório de execução, ou
no destino indicado por `--log-dir`. Os atalhos Make do DGBOT usam
`artifacts/install/run.XXXXXX/`, também ignorado pelo Git. A cópia baixada do pacote
bootstrap pode estar ali. São dados locais; revise logs antes de compartilhar.
Código 0 significa conferência/preparação aprovada, 1 significa pendências no
check e 2 indica argumentos/plataforma/recusa do instalador. Falhas de comandos
de instalação preservam o código retornado pelo comando; ele também pode ser
1 ou 2. SIGINT/SIGTERM produzem 130/143. Falha não desfaz pacotes já instalados;
é possível revisar o log e repetir o mesmo comando, preservando cada tentativa.

Primeira versão, ainda vinculada ao workspace, em 10/11/2026: fluxo coberto por testes com apt/sudo/curl/rosdep
**falsos**, incluindo nativo e WSL2 amd64/arm64, confirmação, exclusão mútua,
fontes legadas, repetição, falhas e checksum. `make test-tools`: **163 casos
aprovados**, incluindo os **46** novos do instalador. Sintaxe Bash,
`git diff --check` e 127 links/âncoras locais dos documentos revisados passaram.
`--dry-run` e `--check` foram
executados no WSL2 amd64 existente. O plano passou; após incluir as ferramentas
de CI headless, o check identificou **`xvfb` ausente**, com rosdep e bibliotecas
Python satisfeitos. A recusa foi mantida e nada foi instalado. O download oficial foi
conferido por SHA-256 sem instalar/executar o pacote. **Não** foi feita uma
instalação real do zero em nova VM/WSL, nem aceite ARM64 ou gráfico. Testes
de plataforma são fixtures, não prova de compatibilidade de todo hardware.

Revisão autônoma em 10/11/2026: `make test-tools` aprovou **179 casos**,
incluindo **62** do instalador. As fixtures copiaram só o arquivo para uma
pasta sem src/Git/auxiliares e aprovaram plano, check e instalação simulada.
Também validaram workspace arbitrário, caminhos com espaços, projeto não
inferido, argumentos inválidos, destinos de logs e ambos os locks. O plano
geral e o plano Make com workspace passaram no WSL2 existente; o check geral
identificou `xvfb` e `ros-jazzy-nav2-bringup` ausentes, sem iniciar resolução
de projeto ou instalação. Sintaxe Bash, diff e 127 links/âncoras passaram.
As novas dependências explícitas têm candidatos no cache apt local amd64;
isso não substitui uma instalação real limpa, ensaio ARM64, teste gráfico
ou CI remota. Não houve novo aceite de simulação/hardware do DGBOT.
