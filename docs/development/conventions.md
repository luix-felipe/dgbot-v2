# Convenções de Desenvolvimento

## Nomes

- Pacotes: `dgbot_<dominio>`.
- Executáveis e nós: `snake_case`.
- Tópicos, serviços e actions: nomes relativos em `snake_case`.
- Frames TF: `snake_case`, sem `/` inicial.
- Launch files: `<cenario>.launch.py`.
- Configurações: YAML agrupado por pacote e finalidade.

Nomes públicos não devem incluir números de dispositivo, portas seriais ou
detalhes de fabricante quando isso impedir a troca do backend.

## Organização

- Código e configuração pertencem ao pacote responsável.
- `dgbot_bringup` compõe pacotes; não implementa drivers.
- `dgbot_description` descreve o robô; não decide missões.
- Hardware real e simulado devem possuir seleção explícita.
- Artefatos gerados ficam em `build/`, `install/`, `log/` ou `artifacts/`.

## Linguagens

- Nós, drivers, plugins, safety e ferramentas executadas continuamente são
  implementados prioritariamente em C++.
- Launch files são escritos em Python (`*.launch.py`).
- Python permanece permitido para testes e ferramentas offline quando reduzir
  complexidade; um nó de runtime em Python exige justificativa documentada.
- Pacotes com código C++ usam `ament_cmake`, warnings de compilador e testes.

## Qualidade

Cada etapa deve incluir:

1. contrato de entradas, saídas e frames;
2. configuração mínima reproduzível;
3. teste automatizado quando aplicável;
4. roteiro de validação manual;
5. atualização da documentação.

Antes de integrar:

```bash
colcon build --symlink-install
colcon test
colcon test-result --verbose
```

## Dependências Python e ROS

O [requirements.txt](../../requirements.txt) declara as dependências Python
externas diretas: NumPy para validação numérica, pytest para testes e PyYAML
para configuração/exportação. Ele não instala o workspace ROS, drivers,
Gazebo ou bibliotecas nativas. Essas dependências continuam declaradas nos
`package.xml` e devem ser resolvidas por apt/rosdep para o Jazzy.

No ambiente padrão Ubuntu 24.04, preferir `python3-numpy`, `python3-pytest` e
`python3-yaml` via apt/rosdep. Pacotes como `rclpy`, `launch`, `launch_ros`,
`ament_index_python`, `xacro` e mensagens ROS não entram no requirements de
PyPI; precisam do underlay/overlay corretos. A CI continua usando apt/rosdep,
sem substituir bibliotecas ROS por pacotes pip de mesmo nome.

Para ferramentas Python em ambiente virtual opcional, usar o Python 3.12 do
sistema e preservar acesso aos pacotes apt. Com `python3-venv` instalado:

```bash
source /opt/ros/jazzy/setup.bash
/usr/bin/python3 -m venv --system-site-packages .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
# Para testes que importam pacotes deste workspace, depois do build:
source install/setup.bash
```

Não usar `sudo pip`, `--break-system-packages`, Conda ou outro Python para
substituir o interpretador das extensões binárias do ROS. O venv é opcional;
o fluxo Make/colcon padrão usa o ambiente Jazzy/Ubuntu. Desativá-lo antes de
build/aceite se alterar a seleção de interpretador ou módulos do sistema.

As faixas do requirements mantêm o baseline NumPy 1.x e evitam mudanças de
major não avaliadas; não são um lock integral nem uma garantia de segurança
de todas as versões permitidas. A configuração local observada em 28/10/2026
usa NumPy 1.26.4, pytest 7.4.4 e PyYAML 6.0.1, fornecidos pelo Ubuntu, com seus
patches de distribuição. Alterar faixas/major exige validação e registro;
não congelar wheels antigos de PyPI como se incluíssem patches do Ubuntu.

As regras de contribuição para agentes ficam no
[AGENTS.md da raiz](../../AGENTS.md), seguindo a
[convenção documentada do Codex](https://learn.chatgpt.com/docs/agent-configuration/agents-md).

## Atalhos do workspace com Make

O [Makefile](../../Makefile) segue a organização por etapas e a ajuda extraída
de descrições `##` da [referência RV32-multicycle](https://github.com/cmosuea-arch/RV32-multicycle/blob/main/Makefile).
A organização foi adaptada ao ROS; não foram importados scripts/receitas do
projeto de processador. Diferentemente da referência, o alvo padrão é `help`,
sem execução automática de build, testes ou simulação.

As receitas delegam a [scripts/ws.sh](../../scripts/ws.sh), que usa Bash,
carrega Jazzy e, quando necessário, o overlay. `colcon` continua responsável
por compilar/testar e os launches existentes mantêm as validações de perfil,
grafo e prontidão. Não há lógica de driver ou safety no Makefile.

| Grupo | Alvos |
|---|---|
| Ambiente | `help`, `doctor`, `list` |
| Build/teste local | `build`, `test`, `test-results`, `test-tools` |
| Perfis | `description`, `base`, `sim`, `localization`, `slam`, `navigation`, `mission`, `commissioning` |
| Sensores sintéticos | `sensors-offline`, `sensors-replay` |
| Consulta/encerramento | `status`, `health`, `shutdown` |
| CI | `ci`, `ci-build`, `ci-static`, `ci-mock`, `ci-motion-sim`, `ci-simulation` |

```bash
make build PACKAGES=dgbot_sensors BUILD_TYPE=Debug
make base BACKEND=sim HEADLESS=true GUI=false
make sim HEADLESS=true GUI=false RVIZ=false
make navigation MAP="/caminho com espaços/map.yaml"
make health
make shutdown
make ci  # build -> static -> mock, sem Gazebo
```

`PACKAGES` vazio seleciona todo o workspace. No build usa `--packages-up-to`,
incluindo dependências locais; no teste usa `--packages-select`. `make test`
exige build/overlay existentes, executa sequencialmente e sempre mostra o
relatório mesmo quando há falha. Um resultado posterior bem-sucedido não
apaga o código de erro anterior. `test-results` apenas consulta o build local.

Variáveis exportadas: `ROS_SETUP` (padrão `/opt/ros/jazzy/setup.bash`), `OVERLAY`
(`install/setup.bash`, relativo à raiz ou absoluto), `BUILD_TYPE`, `PACKAGES`,
`BACKEND`, `GUI`, `HEADLESS`, `RVIZ`, `PAYLOAD`, `AUTO_ARM`, `MAP`, `PARAMS_FILE`,
`MISSION_FILE` e `BAG`. Booleanos usam `true`/`false`; seleção de pacote usa nomes
separados por espaços. Arquivos de navegação são passados como argumentos
individuais, sem `eval`. Não há encaminhamento genérico de `LAUNCH_ARGS`.

`BACKEND` só admite `mock`/`sim` nos perfis compatíveis. Sem valor, `base` e
`description` usam mock, e os demais perfis de movimento usam sim. Navegação
não executa missão por padrão; `make mission` faz opt-in explícito. O default
`AUTO_ARM=true` conserva o comportamento do supervisor **mock/sim**, não é
armamento de hardware físico. A fonte de teste fica desabilitada. `status`,
`health` e `shutdown` usam o `ROS_DOMAIN_ID` do terminal; aceitação de shutdown
não comprova a conclusão da sequência nem parada física.

`commissioning` não aceita troca para transporte físico. Alvos `real`,
`hybrid` e `real-sensors` falham explicitamente, sem fallback. Não há `clean`,
`setup`, instalação com sudo, reset de falhas ou serviço de armamento nos
atalhos. Usar os procedimentos de cada sprint para ações físicas.

`ROS_DOMAIN_ID=191 make sensors-offline` inicia apenas instrumentação sintética,
inicialmente inválida, em domínio exclusivo de 1 a 232 com descoberta local.
Não aceita `BACKEND` ou opções de movimento. `sensors-replay BAG=...` exige
bag sintético com manifest/hashes e allowlist de dados; não reproduz comandos,
serviços ou TF da base. Detalhes e limites em
[validação de sensores](../validation/sensors.md). `real-sensors` continua bloqueado.

Build/testes locais usam `build/`, `install/` e `log/`; os alvos `ci-*` usam o
overlay próprio de `scripts/ci.sh`, que continua escolhendo o underlay Jazzy e
respeitando `DGBOT_CI_DIR`, `DGBOT_CI_WORKERS` e `DGBOT_CI_DOMAIN_ID`. Não
confundir os dois overlays: `make build` não prepara `make ci-static`; para
isso executar `make ci-build`. Um override de `ROS_SETUP` não reconfigura a CI.

`.NOTPARALLEL` impede que `make -j` execute alvos simultâneos neste arquivo;
um lock também rejeita build/test local de outra invocação. Isso não altera
o paralelismo interno do compilador. Perfis ROS continuam usando seus locks
de domínio; executar somente um perfil completo por domínio DDS.

`make test-tools` usa ferramentas falsas em diretórios temporários, sem ROS,
DDS, Gazebo ou dispositivos. O gate `ci-static` também executa esses testes e
inclui seu JUnit no resumo, mantendo a recusa de um gate colcon vazio. A
prévia `make -n <alvo>` mostra a receita sem executar o helper ou carregar ROS.

Verificação local inicial em 28/10/2026, anterior à instrumentação da Sprint 14:
37 testes dos atalhos aprovados, `doctor` e
`list` executados, build de `dgbot_description` concluído por `make build
PACKAGES=dgbot_description` e suas três suítes/30 casos aprovados por `make
test PACKAGES=dgbot_description`. O resumo padrão do colcon também conta os
três wrappers CTest (33 no total), não 33 casos distintos. Nenhum launch,
serviço ROS, Gazebo ou hardware foi iniciado nesse aceite; o workflow remoto
e os gates completos de CI não foram executados nesta alteração.

## CI e regressão reproduzível

O workflow [Jazzy contracts and simulation](../../.github/workflows/ci.yml)
separa contratos/mock da regressão Gazebo. Pushes e pull requests executam
build, testes estáticos/C++ e gates de mock, safety, bringup e Modbus TCP
loopback. A simulação completa roda diariamente às 06:00 UTC e por execução
manual com `simulation=true`; não é condição para cada alteração pequena.

A imagem oficial ROS Jazzy/Ubuntu 24.04 e as Actions estão fixadas por digest
ou commit. As dependências apt/rosdep continuam vindo dos repositórios ativos:
isso **não** é um lock completo de versões nem uma promessa de reprodução
bit a bit. Cada build salva revisão, hashes dos arquivos, estado da árvore e
versões dpkg; atualizar a imagem ou as dependências exige rever os resultados,
sem atualizar baselines
de teste automaticamente. Sintaxe: [documentação oficial GitHub Actions](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax).

O mesmo ponto de entrada pode ser usado localmente, com as dependências Jazzy
já instaladas e em uma sessão de teste isolada, sem hardware físico:

```bash
bash scripts/ci.sh build
bash scripts/ci.sh static
bash scripts/ci.sh mock
# Gates opcionais e mais demorados:
bash scripts/ci.sh motion-sim
bash scripts/ci.sh simulation
```

Os comandos não instalam dependências nem acessam destinos físicos. Os outputs
ficam em `artifacts/ci/` (ignorado pelo Git); `DGBOT_CI_DIR` permite escolher
outro diretório de build/instalação/resultados. Cada execução de teste ganha um
diretório próprio, e os cenários dinâmicos usam descoberta local, domínio DDS
isolado e, quando aplicável, partição Gazebo exclusiva. Não executar gates
concorrentes na mesma árvore de build. A CI usa executores sequenciais para
evitar interferência entre os cenários.

As opções `DGBOT_ENABLE_*_TESTS` continuam desligadas por padrão no build normal;
o script as habilita explicitamente, sem iniciar testes durante o build.
`static` exclui os testes `*_runtime`; `mock` seleciona somente os gates sem
Gazebo e os cinco casos mock do bringup; `simulation` seleciona localização,
SLAM, navegação e bringup integrados. `motion-sim` executa o validador C++ com
diagonais e movimentos combinados contra ground truth. Logs, XML/JSON e versões
são publicados como artefatos por 14 dias, inclusive quando um gate falha.
O resumo de cada gate considera somente XML novo daquela execução, sem somar
resultados antigos ou contar novamente os wrappers do CTest. Ausência de
resultados novos reprova o gate, mesmo se um filtro não selecionar testes.

Criar o workflow no repositório não equivale a executá-lo no GitHub: a primeira
execução remota depende de publicação e Actions habilitado. Não declarar
aprovação remota apenas com resultados locais.

## Referências externas

Exemplos e tutoriais devem seguir a política de autoridade, compatibilidade e
licenciamento descrita em [Referências Técnicas](../references.md). Material de
outra distribuição ROS 2 é aprendizado, não API válida automaticamente no
Jazzy.

## Segurança

- Nunca publicar comandos de movimento sem uma autoridade de comando definida.
- Ausência, atraso ou invalidez de comando deve resultar em estado seguro.
- Integração real requer limites, timeout, E-stop físico e validação incremental.
- Segredos, endereços locais e credenciais não entram no Git.
