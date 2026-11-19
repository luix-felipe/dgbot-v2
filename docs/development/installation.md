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

## Migração do DGBOT para o NUC

Roteiro preparado em 18/11 e atualizado para o handoff em **19/11/2026**,
**não executado no NUC**. O responsável
informou NUC11TNHi7/Core i7-1165G7, 32 GB dual-channel. São informações de
planejamento; confirmar sistema, armazenamento, refrigeração e alimentação
no destino. Não é inventário físico aprovado do AMR.

### Ponto de passagem em 19/11/2026

Este é o estado para o operador/agente que receber as fontes. Ler também
[AGENTS.md](../../AGENTS.md#retomada-no-nuc),
[contratos](../contracts.md) e o
[relatório final da origem](../validation/autonomy.md#regressão-local-antes-do-nuc--consolidada-em-19112026).
Não iniciar uma nova sprint ou liberar hardware por assumir que mudar de
computador encerrou as validações.

| Área | Evidência na origem | Próxima ação no destino |
|---|---|---|
| Fontes | Base `93f55b6` com alterações locais; não é uma release nova publicada | Conferir a revisão realmente recebida e preservar mudanças antigas do NUC |
| Build/estático/mock | Sete pacotes, 620 estáticos e 91 mock principais + cinco de bringup aprovados | Repetir em overlay novo no NUC; não herdar esse aceite automaticamente |
| Replay EKF | 17 casos C++ em memória, incluídos nos 620; sem DDS/GPU | Reexecutar como teste numérico, não como prova do caminho ROS/TF ou calibração |
| Simulação integrada | Último gate ainda tem dois casos SLAM e missão Nav2 com 20 kg simulados reprovados | Reproduzir com captura temporal e investigar; causa não demonstrada |
| Hardware físico | Gates 13/14/15 pendentes; real/hybrid/sensores reais bloqueados | Não conectar, consultar, habilitar ou calibrar dispositivos por efeito desta migração |

As versões observadas na origem foram robot_localization 3.8.4, rclcpp
28.1.23, ros2_control 4.50.0, mecanum_drive_controller 4.43.1 e libmodbus
3.1.10. Servem para comparação, **não** para pin/downgrade automático. No
destino, registrar versões de fato e conferir headers/APIs antes de adaptar
código. Nenhum desses números é medida ou especificação do AMR.

### Recebimento das fontes e dos documentos

- Se já houver desenvolvimento no NUC, inspecionar seu `git status` antes de
  copiar/atualizar. Não sobrescrever esse checkout nem usar reset/clean para
  fazer a migração caber; preferir uma nova pasta, preservando ambas as árvores.
- Com Git, conferir commit **e** alterações locais na origem e no destino.
  Um clone só leva o que foi publicado; o teste novo e os ajustes locais de
  CMake, scripts e documentos não aparecem por partir apenas de `93f55b6`.
  Commit/push exigem solicitação do responsável; não são etapa automática.
- Levar `AGENTS.md`, README, docs, Makefile, scripts, src, mapas e demais
  recursos de fonte, inclusive arquivos novos intencionais. Conferir ao menos
  `src/autonomy/localization/test/test_ekf_replay.cpp` e o argumento
  `--base-paths` do teste em `scripts/ci_gate.sh`. Nunca substituir CAD/malhas
  ou configurações por versões antigas para resolver uma diferença de cópia.
- Os artefatos `artifacts/ci-nuc.SsKS8X/`, seus resultados e
  `migration-validation.json` são **locais à origem e ignorados pelo Git**.
  Sua ausência em um clone não é falha do código e não deve virar link
  obrigatório de startup. O relatório central preserva os IDs/resultados;
  se forem necessários os logs completos, copiá-los separadamente como evidência.
- O snapshot aprovado `results/mock.khvs3qvs/sources.tar.gz`, dentro daquela
  raiz de artefatos, contém as fontes ensaiadas e a correção do runner, mas
  **precede** o fechamento documental e esta atualização de `AGENTS.md`.
  Não usá-lo sozinho como se contivesse o handoff mais recente. Preferir a
  cópia atual das fontes/documentos; se reconstruir por snapshot, conferir
  seu SHA-256 e atualizar os documentos de handoff separadamente, sem
  reinterpretar o snapshot antigo como nova evidência de teste.
- Não levar o home do WSL, configurações globais do VS Code, caches,
  overlays ou variáveis gráficas Windows/D3D12. No editor do NUC, selecionar
  o Python Linux 3.12 do sistema, não um caminho `C:\...\python.exe`.
  Para a CLI ROS, usar Make ou carregar o underlay/overlay reconstruído.
- Mapas versionados atuais são de simulação; geometria e extrínsecas CAD
  são baseline de software. Não transformá-los em mapa/calibração física
  nem promover registradores sintéticos/históricos a mapa do CLP.

Conferência inicial, a partir da raiz recebida, sem iniciar o robô:

```bash
pwd
# Quando a cópia tiver histórico Git:
git rev-parse HEAD
git status --short
git diff --check

cat /etc/os-release
uname -r
/usr/bin/python3 --version
bash scripts/install.sh --dry-run --workspace "$PWD"
```

Os comandos acima são um roteiro, não resultados observados no NUC. Não
versionar IPs, seriais, credenciais ou dumps de configuração local. Antes de
qualquer runtime, confirmar domínio DDS exclusivo, grafo local conhecido e
ausência de perfis físicos concorrentes; preflight/lock não são barreiras
físicas. Se faltar dependência ou permissão de sockets/renderização, registrar
o bloqueio e solicitar a ação necessária, sem instalar ou remover guardas
implicitamente.

### Ordem de execução no destino

1. **Preservar a revisão de software.** Registrar `git rev-parse HEAD` e
   `git status --short` na origem. Transferir a mesma revisão e mudanças
   intencionais ainda não commitadas, quando existirem, incluindo código,
   configuração, CAD/malhas e mapas versionados. Não copiar o home inteiro,
   credenciais, configurações locais de dispositivos, `.venv/`, `build/`,
   `install/`, `log/` ou artefatos para reutilizar como instalação. Conservar
   as evidências antigas separadamente: a nova máquina gera rodadas novas.
   O Git não transfere automaticamente mudanças locais não publicadas.
2. **Preparar o Ubuntu 24.04 nativo.** Usar usuário comum e Python 3.12 do
   sistema. Na raiz transferida, executar explicitamente o instalador com
   `--workspace`, depois `make install-check` e `make doctor`. Não executar
   o instalador como efeito de build/teste e não instalar driver físico por
   suposição. Apt/rosdep não são um lock de versões; comparar os manifests.
3. **Primeiro aceite sem runtime.** Em workspace novo, compilar/testar
   localização com os comandos abaixo. Os gates Gazebo são OFF no build
   local padrão; não reutilizar um CMakeCache antigo com runtime habilitado.
   O replay numérico testa a biblioteca upstream sem DDS/GPU, não a física.
4. **Aceite DDS sintético.** Só em domínio local exclusivo e ambiente de
   bancada, executar `ci-build`, `ci-static`, `ci-mock`, em sequência. Os
   preflights/locks e processos pertencem ao ensaio. Não rodar contra um
   grafo desconhecido, redirecionar fixture TCP ou confundir localhost com
   aprovação física. Não conectar/autorizar CLP, drives, USB/sensores reais
   como parte desta migração; gates de 13/14/15 continuam necessários.
5. **Aceite simulado no destino.** Após o anterior, conferir o renderizador
   real nos logs Ogre e executar `ci-motion-sim` e `ci-simulation`. No NUC
   nativo, não transportar `GALLIUM_DRIVER=d3d12` do WSL nem forçar fabricante
   automaticamente. Renderização nativa é seleção explícita, não garantia
   de desempenho. Não ampliar watchdogs, alterar massa/sensores ou tolerâncias
   para esconder falha. As três reprovações integradas anteriores permanecem
   abertas até uma nova rodada integrada aprovada.

Comandos do roteiro, para o operador no destino — não executados aqui:

```bash
# Na raiz do workspace transferido; revisar o plano antes da instalação.
bash scripts/install.sh --dry-run --workspace "$PWD"
bash scripts/install.sh --install --workspace "$PWD"
make install-check
make doctor

# Primeiro, núcleo/contratos em build local novo, sem testes de runtime ON.
CMAKE_BUILD_PARALLEL_LEVEL=2 make build PACKAGES=dgbot_localization
make test PACKAGES=dgbot_localization
make test-tools

# Em seguida, overlay independente e próprio da CI.
# Domínio de exemplo: confirmar exclusividade no destino antes de usar.
export DGBOT_CI_DOMAIN_ID=166
DGBOT_CI_WORKERS=2 make ci-build
make ci-static
make ci-mock

# Gates pesados SOMENTE no host de simulação preparado e isolado.
DGBOT_CI_RENDERING=native make ci-motion-sim
DGBOT_CI_RENDERING=native make ci-simulation
```

Não iniciar perfis em paralelo, nem editar fontes durante um gate. A política
gráfica default da CI continua software; `native` é opt-in nos dois comandos
acima, sem trocar o backend simulado. `DGBOT_CI_WORKERS=2` limita os workers
de CI, não calibra desempenho do NUC. Ajustes de recursos devem preservar
as regras do ensaio e ser registrados nas evidências.

Se já existir um overlay de CI nesse checkout, escolher um diretório novo
por `DGBOT_CI_DIR`, sem apagar o anterior, e manter essa variável igual em
todos os gates da nova rodada. O nome `artifacts/ci-nuc.SsKS8X` identifica
somente o ensaio da origem: não deve ser copiado nem exigido no destino.
O build local e o build de CI continuam separados. Todo comando que depender
do ambiente ou caminhos da origem deve ser revisto, não contornado por symlink.

Na falha de simulação, preservar primeiro `summary.json`, `timing.jsonl`,
`timing-summary.json`, logs, XML, renderizador observado e versões. Não usar
aprovação isolada, ausência de mensagens ou retorno a zero como fechamento
do gate ou prova de parada física. A renderização deve ser observada no
destino; não forçar D3D12 no Linux nativo ou atribuir a causa ao peso/GPU
sem evidência. Não mudar tolerâncias, watchdogs, massa ou sensores para
produzir aprovação.

Cada rodada de CI já preserva revisão/fontes, versões dpkg, logs e XML em
`artifacts/ci/results/`; localização/SLAM/Nav2 também têm captura temporal
da prioridade 3. Guardar os resultados reprovados e comparar versões,
relógio, renderizador e razões de prontidão. Consultar
[replay numérico](../validation/localization.md#replay-sintético-em-memória--pré-nuc),
[diagnóstico temporal](../validation/localization.md#diagnóstico-passivo-e-correlação-temporal)
e [situação da autonomia](../validation/autonomy.md).

Build/estático/mock aprovados significam NUC preparado para iniciar a
validação simulada, não simulação aprovada. Nem um gate Gazebo aprovado
libera sensores físicos, tração, firmware, E-stop, CLP ou mapa de registradores.

### Registro da nova rodada e ponto de parada

Registrar no relatório central de autonomia, sem recriar READMEs por sprint:

- revisão/mudanças recebidas, data, ambiente observado e versões;
- raiz de CI usada, comandos, resultados finais e tentativas reprovadas ou
  incompletas, sem contabilizar wrappers e testes repetidos;
- renderizador e evidência temporal quando houver simulação, com motivo
  de cada perda de prontidão e sem inferir causalidade só por correlação;
- quais gates foram executados **no NUC**, quais ainda não e quais ações
  físicas continuam sem autorização.

Se os três gates sem Gazebo passarem, avançar somente para a validação
simulada. Se os gates simulados passarem, atualizar a evidência, mas manter
a integração física condicionada aos responsáveis e gates de 13/14/15.
Esta atualização documental não executou comandos no destino nem repetiu
os testes registrados em 19/11.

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
