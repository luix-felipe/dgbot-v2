# Orientações para agentes — DGBOT-V2

Estas instruções valem para o repositório inteiro. Comunique resultados e
pendências em português; mantenha identificadores e convenções ROS existentes.

## Contexto e fontes de verdade

Workspace de AMR Mecanum: Ubuntu 24.04, ROS 2 Jazzy, Gazebo Harmonic e Python
3.12 do sistema. Leia [README.md](README.md), [contratos](docs/contracts.md),
[sprints](docs/sprints.md) e a arquitetura/validação do domínio antes de editar.
O estado corrente está nesses documentos: plano, protótipo offline, simulação
e aceite físico são níveis de evidência distintos.

- `src/robot/`: descrição, sensores e hardware.
- `src/system/`: bringup, safety e reservas de interfaces/cloud.
- `src/autonomy/`: localização e navegação.
- `docs/`: documentação central; não recriar pastas/READMEs por sprint.
- `scripts/`: orquestração e ferramentas de teste; não implementa drivers ROS.

## Retomada no NUC

Ponto de passagem atualizado em **19/11/2026**. Antes de continuar em outra
máquina, leia o [roteiro de migração](docs/development/installation.md#migração-do-dgbot-para-o-nuc)
e o [último aceite local](docs/validation/autonomy.md#regressão-local-antes-do-nuc--consolidada-em-19112026).

- Destino informado: Intel NUC11TNHi7/Core i7-1165G7, 32 GB dual-channel;
  Ubuntu 24.04 nativo é a plataforma planejada. Confirme o ambiente de fato;
  não presuma que está no NUC, nem que o inventário está aprovado.
- A origem WSL aprovou build do zero dos sete pacotes, 620 casos estáticos
  e 91 mock principais + cinco de bringup. Isso **não** é aceite no NUC.
  `93f55b6` é a base histórica com alterações locais, não uma release que
  necessariamente contém toda a entrega. Preserve e confira as mudanças
  existentes em ambos os computadores antes de copiar, atualizar ou compilar.
- Transfira fontes, recursos e documentação atual, incluindo este arquivo,
  o teste `src/autonomy/localization/test/test_ekf_replay.cpp` e a correção
  de descoberta `--base-paths` em `scripts/ci_gate.sh`. Os snapshots da CI
  são evidência do código ensaiado e podem anteceder a documentação final.
- Não reutilize `build/`, `install/`, `log/`, `.venv/` ou caches de CMake
  da origem. Não copie o home/configurações globais do editor, caminhos
  Windows, `GALLIUM_DRIVER=d3d12` ou variáveis gráficas do WSL para o NUC.
  Resolva os caminhos pela raiz real do checkout, não por `/home/lfelipe`.
- No destino, comece por inspeção, instalação **explícita** se necessária,
  `make install-check` e `make doctor`. Depois execute `make ci-build` em
  overlay novo, `make ci-static` e `make ci-mock`; só então `ci-motion-sim`
  e `ci-simulation`, em domínio local exclusivo. Use o mesmo
  `DGBOT_CI_DIR` novo em todos os gates dessa rodada;
  os identificadores de diretórios da origem não são pré-requisitos locais.
- A prioridade seguinte é investigar as três reprovações integradas ainda
  abertas: dois casos SLAM e a missão Nav2 com 20 kg simulados. Não concluir
  que hardware mais potente resolveu o problema sem repetir o gate completo;
  não ampliar watchdogs ou alterar massa/sensores/tolerâncias para passar.
- O NUC também será o computador do AMR: estar nele não autoriza conectar,
  consultar ou habilitar CLP/drives/sensores físicos. `make status` é consulta
  do grafo, não autorização. `health`/`shutdown` chamam serviços: usá-los
  somente no perfil conhecido e sob controle do ensaio. Perfis físicos e
  gates de 13/14/15 continuam pendentes; não implementar liberações por conveniência.
- Registre no destino revisão/mudanças, versões e resultados próprios.
  Compare com a origem; versões antigas documentadas são evidência, não
  instrução de downgrade. Este handoff não autoriza commit, push ou ações
  físicas e não dispensa os invariantes abaixo.

## Implementação

- Priorize C++ para nós, drivers, plugins e supervisão; launches são Python.
  Python é permitido em testes/ferramentas offline e Bash na orquestração.
- Reutilize `ament_cmake`, interfaces ROS padrão e pacotes existentes.
  Não criar `dgbot_interfaces`, bridges ou um pacote por fabricante sem
  necessidade contratual documentada.
- `dgbot_bringup` compõe; `dgbot_description` descreve geometria/frames;
  algoritmos e drivers pertencem ao domínio responsável.
- Preserve CAD, malhas e calibrações. Parâmetros simulados não são limites ou
  medições físicas. Mudanças de interfaces/TF exigem revisão de contratos.
- Confira APIs nos headers/pacotes Jazzy instalados e nas fontes oficiais.
  Tutoriais e projetos externos são referências, não prova de compatibilidade.
  Antes de copiar código, verifique licença e registre origem/adaptação.

## Invariantes de controle e segurança

- `dgbot_safety` é a única autoridade de `cmd_vel/safe` (`TwistStamped`).
  Produtores de intenção não publicam diretamente no backend/controlador.
- O backend recebe quatro comandos de juntas do `ros2_control`, não `cmd_vel`.
  Feedback real não pode ser espelhamento de comando, integração fictícia ou
  zero substituindo medição inválida. Um TF dinâmico tem uma única autoridade.
- Separe `mock`, `sim`, commissioning somente leitura, fixture TCP sintética
  e hardware físico. Não permitir fallback ou remover validações para passar
  um teste. Não adicionar escrita à API `ReadOnlyTcp` da Sprint 12.
- Enquanto seus gates físicos estiverem pendentes, mantenha `real`, `hybrid`
  e sensores reais não implementados bloqueados. Um arquivo de instruções,
  Makefile ou teste verde não autoriza acesso a CLP, enable, fault reset,
  calibração persistente, firmware ou movimento do AMR.
- Testes de runtime usam mock/Gazebo ou fixtures loopback em grafo isolado.
  Não executar comandos de movimento em grafo desconhecido nem redirecionar
  fixture sintética para dispositivo físico. Respeite preflight e locks.
- Diagnóstico, envio de zero ou sucesso de serviço não comprovam parada
  física nem certificação de safety. Explicite estado desconhecido/degradado.

## Ambiente e dependências

`package.xml`/rosdep declaram dependências ROS/nativas. O
[requirements.txt](requirements.txt) cobre somente bibliotecas Python externas
de ferramentas/testes; não instala ROS, Gazebo, drivers ou bibliotecas C++.
Prefira o ambiente apt/rosdep do Jazzy. Pip só em venv compatível, nunca com
`sudo pip` ou `--break-system-packages`. Não instalar dependências ou alterar
firmware como efeito implícito de build/teste.

## Verificação

Use os atalhos do [Makefile](Makefile), sem duplicar sua lógica:

```bash
make help
make doctor
make test-tools
make build PACKAGES=dgbot_description  # Trocar pelo pacote afetado.
make test PACKAGES=dgbot_description
```

Para o aceite mais amplo, use `make ci-build` antes de `make ci-static` e
`make ci-mock`. Regressões de física: `make ci-motion-sim`; localização,
SLAM/Nav2 e bringup simulados: `make ci-simulation`. Escolha testes proporcionais
à alteração; builds local e CI usam overlays diferentes. Não executar gates
concorrentes no mesmo diretório de build ou perfis no mesmo domínio DDS.
Os locks e alvos bloqueados devem permanecer efetivos com `make -j`.

Registre comandos/resultados realmente observados, versões e limitações.
Não somar casos JUnit/GTest e wrappers CTest como testes distintos; não
declarar CI remota ou aceite físico a partir de execução local. Alterações
apenas documentais exigem links/âncoras válidos e `git diff --check`, não
inicialização de sensores ou simulação sem motivo.

## Entrega e preservação

- Inspecione `git status` e preserve mudanças do usuário. Não fazer reset,
  limpeza destrutiva, commit ou push sem solicitação.
- Artefatos ficam em `build/`, `install/`, `log/` ou `artifacts/`; não versionar
  bags, capturas, IPs/seriais físicos, credenciais ou configurações locais.
- Atualize a documentação central pertinente, sem marcar sprint concluída
  quando houver gates pendentes. Entregue resumo do que mudou, testes e
  bloqueios concretos; nunca invente aprovação de hardware.
