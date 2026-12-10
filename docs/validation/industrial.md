# Validação industrial — Sprints 12 e 13

A bancada somente leitura abaixo continua sendo a Sprint 12. Os testes de
tração da Sprint 13 estão na [seção própria](#tração-offline--sprint-13);
ambos os aceites offline são distintos da liberação física.

## Bancada offline

```bash
sudo apt-get install libmodbus-dev libyaml-cpp-dev
source /opt/ros/jazzy/setup.bash
colcon build --symlink-install
source install/setup.bash
ros2 launch dgbot_bringup commissioning.launch.py
```

Esse comando inicia apenas servidor sintético e monitor em TCP loopback,
usando relógio do sistema. Não executa Gazebo nem movimenta mock de rodas.
Use domínio DDS exclusivo e não redirecione essa porta para hardware.
É possível selecionar uma porta não privilegiada com `port:=15021`.

```bash
ros2 topic echo /diagnostics
ros2 service call /hardware/plc/health std_srvs/srv/Trigger '{}'
ros2 topic echo /hardware/plc_mock/status
ros2 param set /plc_mock_server fault freeze_heartbeat
ros2 param set /plc_mock_server fault nominal
```

Falhas disponíveis: `disconnect`, `timeout`, `truncated`, `exception`,
`wrong_transaction`, `wrong_byte_count`, `out_of_range`, `invalid_float`,
`freeze_heartbeat`, `missing_drive`, `fault_drive`, `drive_not_ready` e
`stopped_plc`. `nominal` restaura a fixture. Apenas esse parâmetro do servidor
é mutável; configuração do monitor não é mutável. Ctrl+C encerra ambos os
processos; não existe serviço de armamento nesse perfil.

## Testes automatizados

```bash
colcon test
colcon test-result --verbose
export DGBOT_VALIDATION_DIR="$PWD/log/validation/sprint12"
PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -p no:cacheprovider -q -s -x \
  src/robot/hardware/validation/test_industrial_runtime.py
```

O gate TCP/DDS é opt-in: `-DDGBOT_ENABLE_INDUSTRIAL_TESTS=ON` o registra no
CTest. Em sandbox, pode exigir liberação de sockets locais. O runner usa
porta loopback e domínio DDS próprios por cenário, salva JSON/logs e encerra
somente seus processos. A fixture de escrita intencional envia FC06/FC16/FC23
**ao servidor de teste**, para confirmar a rejeição; isso não é escrita do
cliente de produção nem teste autorizado em um CLP.

Aceite offline exige: decodificação dos dados conhecidos, pelo menos 100
ciclos nominais, detecção e recuperação das falhas, zero funções de escrita
recebidas durante a operação do cliente, serviço de saúde responsivo sem
servidor, configuração inválida recusada antes de TCP, partida recusada em
grafo ocupado, rejeição de duplicata e encerramento com leitura pendente.

## Etapa física — ainda não autorizada por este relatório

Antes de qualquer execução física, obter e revisar:

1. modelo/firmware do CLP e drives, programa carregado e sua versão;
2. mapa oficial: conversão para endereço PDU, funções, bits, tipos, ordens,
   escalas, unidades, intervalos e efeitos de leitura;
3. IP/porta/unit ID, segmentação de rede e taxa de consulta permitida;
4. política temporal física medida/revisada, sem herdar a fixture;
5. diagrama elétrico e procedimento independente do ROS para impedir torque;
6. confirmação de que conexão/leitura/reconexão não altera saídas/permissivos.

O mapa físico deverá usar `kind: physical`, evidência revisada e
`approved: true`. Isso registra aprovação humana; não a substitui. A política
física deverá declarar `policy_kind: physical`, `use_sim_time: false` e todos
os parâmetros temporais. IPs e arquivos locais não devem entrar no Git.

O launch físico exige explicitamente `transport:=physical_tcp`,
`start_mock:=false`, `allow_physical_reads:=true`, `map_file`, `config_file`,
`host`, `port` e `unit_id`. Não há arquivo físico de exemplo pronto para
executar, nem endereço preenchido por hipótese.

Na bancada liberada, confrontar valores com a ferramenta do CLP, medir
latência/perdas/carga de polling e repetir desconexão, programa congelado e
reconexão sob procedimento aprovado. Confirmar ausência de torque e coletar
requisições/diagnósticos. Obter revisão conjunta de software, elétrica,
automação e safety. Nenhum teste de escrita ou movimento pertence a essa
etapa da Sprint 12; isso permanece na Sprint 13 e seus próprios gates.

Arquitetura: [comunicação industrial](../architecture/industrial.md).
Resultado: [relatório da Sprint 12](sprint12-report.md).

## Revisão documental da Sprint 13A

Em 27/11/2026, a revisão do inventário, do contrato e da orientação histórica
do CLP confirmou a lacuna de evidência do G0. A foto recebida indica AS228P
no frontal, corrigindo a referência anterior ao AS228T. O repositório só
contém mapa e protocolo sintéticos para ensaio.
A orientação histórica prevê envio de referências ao CLP e retorno de
estado. A interface instalada e a divisão da cinemática ainda dependem
do projeto vigente da automação.
[Inventário físico](../hardware.md#controle-industrial-e-potência) e
[contratos a fechar em 13A](../sprints.md#13a--contratos-que-precisam-ser-fechados-antes-do-driver).

Em 01/12/2026, o catálogo e o manual de hardware com cobertura do AS228P-A
foram localizados no workspace. O manual interno de integração usa AS228T
e fornece material para confrontar com a versão exportada do projeto. O
manual do conjunto Mecanum descreve redução 20:1 e roda de 101,6 mm para
`TZMW04-100-20-C`. A correspondência desse modelo com os quatro eixos do AMR
e a escala de feedback no CLP continuam pendentes.
[Documentação recebida](../hardware.md#documentação-recebida).

Ordem da coleta documental:

1. **Programa e mapa.** Solicitar à automação uma cópia já exportada do
   projeto vigente, com identificação da versão em uso, e a tabela de
   registradores/variáveis correspondente. Verificar se a entrada prevista
   recebe quatro referências por roda ou um comando de corpo. Marcar quais
   estados são medidos, quais são referências e o que caracteriza um ACK.
2. **Eixos e permissivos.** Vincular cada junta à identificação do drive,
   motor, encoder e redutor. Para os permissivos, obter o diagrama elétrico
   vigente e as condições documentadas de habilitação, perda de comunicação,
   parada e rearme, com revisão da automação e da elétrica/safety.
3. **Critérios de bancada.** A equipe responsável precisa aprovar o método
   independente de impedir torque, as condições de ensaio e os critérios
   de aborto e retorno ao estado seguro antes dos gates físicos.

Esta revisão usa documentação existente. G0 e o aceite físico de 13A
continuam pendentes.

## Tração offline — Sprint 13

O protocolo de teste e suas fronteiras estão em
[arquitetura industrial](../architecture/industrial.md#tração--protótipo-offline-da-sprint-13).
Não é necessário nem permitido fornecer IP, mapa ou acesso ao CLP físico para
executar esses testes. Não existe comando de partida do AMR neste procedimento.

### Reprodução

Executar os gates **sequencialmente por diretório de CI**. O runner usa lock
para impedir que duas execuções coletem XML/estado parcial de testes uma da
outra. Cada execução preserva seus relatórios JUnit/GTest; contar casos reais,
não somar também os wrappers do CTest.

```bash
export DGBOT_CI_DIR=/tmp/dgbot-sprint13-validation
make ci-build
make ci-static
make ci-mock
make ci-motion-sim
```

Esses alvos delegam a `scripts/ci.sh`, com overlay próprio e o mesmo lock;
não reutilizam o build local de `make build`. Para uma nova execução, escolha
um diretório de artefatos exclusivo e preserve logs/XML e um resumo com versões
e identificação da árvore testada antes de remover os arquivos temporários.

`build` habilita `DGBOT_ENABLE_TRACTION_TESTS=ON`; fora desse runner, adicionar
essa opção a `colcon build --cmake-args` para registrar os testes de rede.
Dependências novas declaradas no manifest: `hardware_interface`, `pluginlib`
e `rclcpp_lifecycle`; não há driver de fabricante a instalar nesta etapa.
O ambiente precisa permitir sockets loopback e DDS locais. Uma recusa do
sandbox não é uma falha de comunicação com o AMR: nenhum AMR participa.

| Gate | O que demonstra |
|---|---|
| `test_traction` | Política estrita, bloqueio de destino físico antes de socket, wire codec, sinais/escalas, quantização, rollover, sessão, deadlines, ACK, permissivos e falhas latched |
| `test_traction_runtime` | FC03/FC16 em peer próprio loopback, comando distinto de encoder, lease local, perda de produtor/cliente, duplicata, sucesso Modbus sem aplicação e falhas injetadas |
| `test_dgbot_system_runtime` | Carga via pluginlib/API instalada, lifecycle, interfaces por nome, serviço confirmado, recusa de claims parciais, real bloqueado e erro de read/write |
| `test_traction_chain_runtime` | Safety → Mecanum oficial → plugin → TCP → planta sintética → joint states/odom; seis vetores básicos/combinados, source timeout, inhibit, aquisição congelada e vetor fora do envelope |

O executável `traction_fixture` é compilado somente com testes habilitados,
nunca instalado como serviço industrial. Faz bind exclusivamente loopback em
porta efêmera, aceita apenas os dois blocos do wire contract e possui lease
local. No teste integrado, `SIGUSR1` congela sua aquisição. Essa planta é uma
emulação; mesmo um resultado perfeito não comprova leitura de encoders reais,
trajetória no piso ou tempo de parada do AMR.

Os testes usam comandos pequenos para manter as quatro rodas dentro do
envelope sintético de 2 rad/s; na injeção de excesso, esperam rejeição integral
e falha. O controller manager temporário tem `enforce_command_limits=false`
para não mascarar esse teste com clipping anterior. Nenhum YAML de controle
ou limite de safety dos perfis mock/sim é relaxado.

### Entrega e pendências físicas

Contrato de software, protótipo, fixture e gates offline não encerram a
Sprint 13. A aceitação física depende de G0 e 13C–13E em
[sprints](../sprints.md#sprint-13--tração-real-controlada). O contrato de escrita
físico e a divisão ROS/CLP precisam de revisão conjunta; não há endereço ou
controlword validado nesta entrega. Também permanecem pendentes rampas e
limites elétricos reais, permissivos físicos, exclusão de I/O entre os perfis
e integração operacional do supervisor real. Não simular uma IMU ou habilitar
`auto_arm` para contornar esses requisitos.

### Execução local — 26/10/2026

Registro histórico do ensaio. Os resultados abaixo não foram reexecutados
na revisão documental de 28/10/2026; a disponibilidade das evidências está
descrita na [revisão de rastreabilidade](#rastreabilidade--revisão-de-28102026).

Árvore de trabalho baseada no commit `91548ff`, com alterações não commitadas.
Build dos sete pacotes em `/tmp/dgbot-sprint13.afu4JX`, sem alterar a instalação
do workspace do usuário. Versões: hardware_interface/controller_manager
4.48.1, mecanum_drive_controller 4.42.1, libmodbus 3.1.10, yaml-cpp 0.8.0 e
Gazebo Sim 8.15.0. Não foi executada a CI remota.

Aceite novo: **55 casos**, sendo 26 unitários de política/codec/sessão,
18 TCP sintéticos, 8 de plugin/lifecycle e 3 de cadeia integrada. Os casos
integrados cobrem seis vetores de movimento, source timeout, disable
confirmado, aquisição congelada, vetor fora do envelope, diagnóstico latched
e recusa de novo enable após falha. Nenhum valor é medição do AMR físico.

Regressões e evidências finais:

| Execução | Resultado | Evidência local |
|---|---|---|
| `build` | Sete pacotes compilados; sem warnings de compilação C++; CMake apenas informa opções de outros pacotes não usadas | `results/build.log` |
| `static` | 234 casos, zero erros/falhas/skips, incluindo os 26 novos unitários | `results/static.EdkQIh/test-results.log` e XML por pacote |
| `mock` — CTest | 53 casos, zero erros/falhas/skips, incluindo os 29 novos runtimes | `results/mock.Mtq9sx/test-results.log` e XML por pacote |
| `mock` — bringup | Cinco casos sem Gazebo aprovados; cinco casos de simulação fora desse recorte | `results/mock.Mtq9sx/bringup.xml` e `bringup.log` |
| `motion-sim` | 22 medições aprovadas, duas repetições, mundo mínimo, carga adicional 0 kg | `results/motion-sim.Rqzl07/combined-motion.log` |

Os caminhos da tabela são relativos ao diretório temporário do build. O gate
de movimento terminou com `VALIDATION PASS` e Gazebo encerrou normalmente.
SLAM/Nav2 completos, carga de 20 kg e sensores físicos não foram revalidados
nesta execução; não são resultados herdados para esta sprint.

Durante o desenvolvimento, os testes detectaram e motivaram correções:

- o tratamento de erro desligava o diagnóstico junto com o worker; agora
  `on_error` mantém publicação de falha e a cadeia integrada verifica isso;
- o cancelamento do executor de teste podia anteceder seu início; a fixture
  agora aguarda a inicialização antes de permitir teardown;
- comparações Python respeitam `DiagnosticStatus.ERROR`, pois `level` é
  IDL byte, representado como `bytes` no Jazzy;
- gates simultâneos no mesmo build misturavam XML parcial/de outros gates.
  O runner agora recusa concorrência por lock; o bloqueio foi testado e as
  contagens finais vêm das execuções sequenciais, não das tentativas iniciais.

As primeiras tentativas TCP/DDS foram impedidas pelo sandbox (`EPERM` até para
socket local). O aceite de rede e Gazebo foi executado com permissão para os
testes locais. Isso não concedeu acesso, mapa ou autorização de escrita ao
CLP do AMR. `ReadOnlyTcp`, o mapa da Sprint 12 e seu servidor continuam sem
alterações; as escritas do novo protocolo ocorreram somente no peer sintético.

**Situação:** protótipo offline validado; Sprint 13 ainda em andamento, com
revisão física de 13A e gates 13C–13E pendentes. Nenhum teste confirma E-stop,
STO, permissivo, encoder ou parada física do AMR.

### Rastreabilidade — revisão de 28/10/2026

O diretório `/tmp/dgbot-sprint13.afu4JX` não está mais disponível nesta máquina.
Portanto, os logs/XML da tabela não puderam ser reabertos e seus resultados
não foram reconferidos nesta revisão. As contagens acima são as relatadas no
ensaio de 26/10, não resultados de testes atuais nem aceite físico.

O commit `3a14b7f4b1b2f56c67b48ba3a9f3a22036e69feb` preserva o código e este
relato. Isso não identifica de forma independente a árvore exata executada:
o ensaio ocorreu sobre `91548ff` com alterações locais, sem manifesto de hashes
originais recuperável. Não foram recriados logs, XML ou hashes desse ensaio.

O [registro compacto de rastreabilidade](sprint13-evidence.json) cataloga essas
informações e limitações. É um inventário do relato histórico, **não evidência
bruta recuperada**. Uma nova validação deve executar os gates da seção
[Reprodução](#reprodução) e arquivar seus próprios resultados, versões e hashes,
sem sobrescrever a data ou alegar recuperação do ensaio antigo. Os gates físicos
e os bloqueios de `real`/`hybrid` permanecem inalterados.
