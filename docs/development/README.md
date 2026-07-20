# Desenvolvimento do Workspace

Este guia descreve o fluxo normal de trabalho no `dgbot-v2`. Ele serve para
preparar um terminal, compilar, testar e registrar evidências sem depender de
memória ou de artefatos antigos do `colcon`.

O workspace de refatoração é `/home/luixf/dgbot-v2`. O repositório legado em
`/home/luixf/dgbot` é somente referência e não deve receber alterações.

## Pré-requisitos

- Ubuntu 24.04 e ROS 2 Jazzy.
- `git`, `python3`, `colcon` e as dependências declaradas nos `package.xml`.
- Graphviz apenas para regenerar o diagrama da arquitetura.
- Hardware desconectado durante o desenvolvimento da cadeia de comando e
  safety.

Faça o diagnóstico antes de instalar ou alterar qualquer coisa no host:

```bash
cd /home/luixf/dgbot-v2
./tools/ws.bash doctor
```

Se `rosdep` e dependências ROS ainda não estiverem instalados, siga a seção de
[dependências do README principal](../../README.md#dependencias-do-sistema).
Esses comandos usam `sudo` e modificam o sistema; por isso não fazem parte do
script automático do workspace.

## Preparar Cada Terminal

Depois que existir um build local:

```bash
cd /home/luixf/dgbot-v2
source /opt/ros/jazzy/setup.bash
source install/setup.bash
```

O primeiro `source` carrega o ROS instalado no sistema. O segundo coloca o
overlay deste workspace acima dele. Um terminal aberto antes de um build deve
ser carregado novamente para enxergar arquivos instalados ou pacotes novos.

Confirme o contexto quando houver dúvida:

```bash
pwd
git branch --show-current
printenv | rg '^(ROS_DISTRO|ROS_DOMAIN_ID|RMW_IMPLEMENTATION)='
ros2 pkg prefix dgbot_bringup
```

## Ciclo Diário

### 1. Inspecionar

```bash
git status --short --branch
./tools/ws.bash doctor
./tools/ws.bash list
```

O `doctor` é somente leitura. Dependência ausente deve ser tratada como
problema do ambiente até que o código prove o contrário.

### 2. Compilar

Build completo:

```bash
./tools/ws.bash build
```

Build focado no pacote alterado e em suas dependências:

```bash
./tools/ws.bash build --packages-up-to dgbot_bringup
./tools/ws.bash build --packages-select dgbot_sensors
```

`--packages-select` é incremental: pressupõe que as dependências locais já
foram compiladas. Prefira `--packages-up-to` ou o build completo em uma
instalação nova.

Para mostrar eventos diretamente no terminal durante uma investigação:

```bash
./tools/ws.bash build --event-handlers console_direct+
```

Após o build, recarregue o overlay:

```bash
source install/setup.bash
```

### 3. Testar

Suíte completa, com resultados isolados em `/tmp`:

```bash
./tools/ws.bash test
```

Pacotes selecionados:

```bash
./tools/ws.bash test --packages-select dgbot_sensors dgbot_navigation
```

Checagens rápidas úteis durante a edição:

```bash
python3 -m pytest -q src/dgbot_sensors/test
python3 -m pytest -q src/dgbot_navigation/test
xmllint --noout src/*/package.xml
./tools/ws.bash docs
```

Ao usar `pytest` diretamente, execute um pacote por vez. Vários diretórios de
teste ament na mesma invocação possuem módulos homônimos, como
`test_copyright.py`, e podem causar `ImportPathMismatchError`. O `colcon test`
já isola corretamente os pacotes.

Em ambientes sem acesso à rede, `ament_xmllint` pode falhar ao buscar o schema
remoto do ROS mesmo quando os XMLs locais são válidos. Registre essa diferença
na evidência do teste; não esconda outras falhas do `colcon`.

### 4. Validar o Perfil Alterado

Inspecione primeiro os argumentos, sem iniciar nós:

```bash
ros2 launch dgbot_bringup sim.launch.py --show-args
ros2 launch dgbot_bringup real_sensors.launch.py --show-args
```

Depois execute somente o perfil compatível com o ambiente:

```bash
ros2 launch dgbot_bringup sim.launch.py
```

O perfil `real_sensors` requer LiDAR e câmera conectados, mas não habilita
tração. Ainda não existe um `real.launch.py` operacional para o AMR completo.

## Estratégia de Debug

Investigue de baixo para cima, evitando ajustar parâmetros antes de confirmar
que os dados básicos existem:

1. processo e nó estão ativos;
2. tópico existe e o tipo é o esperado;
3. há publicador, assinante e QoS compatível;
4. frequência, timestamp e `frame_id` são coerentes;
5. a árvore TF conecta os frames necessários;
6. parâmetros e lifecycle estão corretos;
7. só então revisar algoritmo, costmap ou controlador.

A [referência de terminal](terminal_reference.md) reúne os comandos usados em
cada camada.

## Evidências Locais

Use `artifacts/` para bags, PDFs de TF e logs temporários. Esse diretório é
ignorado pelo Git. Uma evidência que precisa permanecer no projeto deve ser
resumida em `docs/validation/`, com data, commit, perfil, comando e resultado.

Exemplo de contexto mínimo:

```text
Data: 2026-07-18
Branch/commit: refactor/architecture-v2 / SHA_AQUI
Perfil: sim
Comando: ./tools/ws.bash test --packages-select dgbot_navigation
Resultado: aprovado; 3 testes
Observações: dependências externas já instaladas
```

Não versione credenciais, dumps de rede, bags grandes nem dados pessoais.

## Antes de Encerrar uma Mudança

- O build dos pacotes afetados termina sem erro.
- Os testes relevantes passam e as exceções de ambiente estão registradas.
- Launches continuam exigindo perfil e fonte de tempo explícitos.
- Novos tópicos, frames, parâmetros e protocolos aparecem nos
  [contratos de interfaces](../architecture/interface_contracts.md).
- O [status vivo](../status.md) e o [roadmap](../roadmap.md) refletem mudanças
  de prontidão.
- Links locais da documentação passam em `./tools/ws.bash docs`.

## Próximas Leituras

- [Referência de comandos Linux e ROS 2](terminal_reference.md)
- [Mapa macro da arquitetura](../architecture/amr_architecture_map.md)
- [Contratos de interfaces](../architecture/interface_contracts.md)
- [Roadmap vivo](../roadmap.md)
- [Troubleshooting](../troubleshooting/README.md)
