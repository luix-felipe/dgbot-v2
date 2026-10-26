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
