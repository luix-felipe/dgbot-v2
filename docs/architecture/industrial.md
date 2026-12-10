# Comunicação industrial — Sprints 12 e 13

A seção inicial documenta o cliente **somente leitura** da Sprint 12, que
permanece inalterado. O [protótipo de tração](#tração--protótipo-offline-da-sprint-13)
ao final usa protocolo e transporte separados, exclusivamente sintéticos.

O perfil de comissionamento observa dados, não controla rodas. O caminho
planejado é NUC → Modbus TCP → Delta AS228P → CANopen/CiA 402 → quatro eixos.
O frontal do CLP indica AS228P. A variante completa, o programa, o barramento
implantado e o mapa de dados dependem da revisão do projeto de automação.
[Inventário físico](../hardware.md#controle-industrial-e-potência).

## Componentes

`dgbot_hardware` contém o parser/codec e transporte C++, o nó `plc_monitor` e
o servidor de bancada `plc_mock_server`. `dgbot_bringup/commissioning.launch.py`
inclui apenas o launch industrial do pacote de hardware. Não carrega modelo,
Gazebo, controller manager, Mecanum, EKF, Nav2 ou autoridade de velocidades.
Não habilita safety e não expõe interfaces de comando `ros2_control`.

O transporte encapsula `libmodbus`; sua API pública permite apenas conexão,
fechamento e leitura. Aceita somente FC03/FC04 (registradores), sem escrita,
requisição arbitrária ou recuperação automática da biblioteca. FC01/FC02
também não estão implementadas: só serão adicionadas se um mapa aprovado as
exigir. O servidor de teste rejeita todas as funções que não sejam FC03/FC04.

Conexão TCP numérica IPv4, envio e resposta têm prazo limitado. Não há DNS,
varredura de portas nem descoberta de endereços. O receive usa um prazo para
a resposta completa, sem renová-lo para cada byte. Um worker possui o socket;
publicação ROS e consulta de saúde não executam I/O de rede. Reconexão usa
espera exponencial limitada; encerramento interrompe a espera e aguarda o
I/O limitado antes de destruir o worker.

## Seleções e barreiras

| Seleção | Mapa/política | Destino | Autorização |
|---|---|---|---|
| `mock_tcp` | `synthetic` | somente 127.0.0.1, porta não privilegiada | sem autorização física |
| `physical_tcp` | `physical`, mapa revisado e aprovado | IPv4, porta e unit ID explícitos | `allow_physical_reads=true`, `start_mock=false`, política física explícita |

O perfil físico não tem IP, porta, unit ID, mapa ou arquivo de política padrão
no launch. O nó também rejeita política sintética e parâmetros temporais
implícitos em modo físico. Não existe mapa físico distribuído neste commit.
`approved` registra uma revisão documental: não é assinatura digital nem prova
automática de que o programa carregado no CLP corresponde ao documento.

O mapa `industrial_mock_map.yaml` é uma fixture inventada para testes locais,
**não um mapa Delta**. O launch só inicia seu cliente após o próprio mock
confirmar o bind da porta. Conflito de porta não deve permitir que esse mapa
seja consultado em outro listener. `start_mock=false` é uma escolha explícita
para uma bancada externa; não usar redirecionamento de porta para um CLP.

Antes da partida, um lock por usuário/domínio DDS e descoberta finita rejeitam
outra sessão ou autoridades de movimento/simulação. O lock é compartilhado
com os perfis da Sprint 11. O preflight de commissioning confere o domínio
efetivo e a disponibilidade de sockets locais. Durante a janela de três
segundos, ele procura publishers no grafo e também verifica o pareamento DDS
de uma assinatura passiva em `/cmd_vel/safe`, sem consumir comandos no monitor.
Configuração do monitor é imutável; mudar destino,
mapa, relógio ou política exige reinício. `backend:=real`/`hybrid` continuam
bloqueados nos launches de movimento.
Descoberta DDS finita é uma verificação de partida, não prova de ausência de
participantes futuros ou invisíveis por problemas de rede. O lock coordena
partidas locais; nenhum dos dois mecanismos é barreira física certificada.

## Contrato do mapa, schema 1

Metadados obrigatórios: `map_id`, `revision`, `kind`, `read_only=true`, ordens
de bytes/palavras e evidência com fonte, versão esperada do programa, revisor
e aprovação. Cada campo declara nome, componente, papel, função, endereço,
tipo, unidade, escala, offset, mínimo/máximo, acesso `read` e ausência de
efeitos colaterais de leitura. Chaves desconhecidas/duplicadas são recusadas.

- `address` é o endereço PDU zero-based, não a notação 3xxxx/4xxxx do manual.
  A conversão deve constar da revisão; o software não tenta adivinhar a base.
- Tipos: `u16`, `i16`, `u32`, `i32`, `f32`; bit opcional de uma palavra `u16`.
  A ordem dos bytes/palavras do valor é explícita, após o framing Modbus.
- Decodificação: `valor = bruto * scale + offset`; rejeita NaN, infinito e
  valor fora da faixa, sem substituí-los por zero válido.
- Exige heartbeat e running do CLP, ready/fault de cada um dos quatro drives.
  Campos adicionais são telemetria. Esses significados precisam ser ligados
  ao manual/programa físico, não a suposições sobre CiA 402.
- Agrupa somente palavras aprovadas adjacentes/sobrepostas da mesma função,
  até 125 por requisição e 32 blocos por mapa. Não lê lacunas desconhecidas.

Uma rodada completa substitui o snapshot anterior. Falha parcial não mistura
valores novos com valores velhos apresentados como uma amostra completa.
Blocos distintos **não são um snapshot atômico do CLP**: se coerência entre
blocos/múltiplas palavras for necessária, o programa/mapa aprovado deverá
oferecer mecanismo específico. Não há tal garantia nesta fixture.

## Interfaces e validade

| Interface | Tipo | Semântica |
|---|---|---|
| `diagnostics` | `diagnostic_msgs/msg/DiagnosticArray` | reliable/volatile, depth 10, publicação em parede a 10 Hz; CLP e quatro drives |
| `hardware/plc/health` | `std_srvs/srv/Trigger` | consulta sem efeitos; success somente com os cinco componentes saudáveis |
| `hardware/plc_mock/status` | `diagnostic_msgs/msg/DiagnosticArray` | exclusivo da bancada; fault selector, contadores de conexões e funções recebidas |

Os diagnósticos se chamam `dgbot_hardware/plc` e
`dgbot_hardware/drive/{front_left,front_right,rear_left,rear_right}`. Contêm
mapa/revisão, `expected_program_version` (declarada, **não lida do CLP**),
conexão, idade da amostra/heartbeat, tentativas, ciclos, conexões e valores
com flags `.valid` e unidade. Valor antigo pode permanecer visível para
diagnóstico, mas sua flag não o apresenta como atual. O receptor também deve
expirar o diagnóstico se o próprio monitor parar de publicar.
O header registra a publicação ROS, não um timestamp de aquisição do CLP ou
encoder; esses dados não são entrada de odometria/estimação nesta sprint.

TCP conectado não basta: contador de heartbeat precisa avançar após pelo
menos duas observações, inclusive depois de reconectar; amostra deve
ser recente e válida, PLC running, drives ready e sem falha. Contador igual
após reconectar não renova a vida do CLP. Toda medida de idade e prazo usa
relógio monotônico; `use_sim_time=true` é recusado.

`read_only=true` e `motion_permission=false` permanecem explícitos. Saúde de
comunicação não é autorização de movimento, entrada certificada de safety ou
substituto do E-stop. Não há publisher de `joint_states`, odometria, TF,
`cmd_vel/*` ou `system/ready`, nem cliente de armamento/reset.

## Fronteira física

A Sprint 12 não implementa CANopen direto no NUC, habilitação, controlword,
reset de falha, escrita de heartbeat, plugin real, cinemática no CLP ou
calibração de encoders. O diagnóstico de drives só pode refletir os dados
que o CLP disponibilizar oficialmente. A localização da cinemática real
continua uma decisão pendente para a Sprint 13.

Leitura de protocolo não prova ausência de torque: elétrica/automação devem
confirmar que conexão, leitura e reconexão não produzem efeitos no programa
do CLP. Isso exige revisão e ensaio sem torque, fora do aceite offline.

Referências: [API de leitura libmodbus](https://libmodbus.org/reference/modbus_read_registers/),
[timeout de resposta](https://libmodbus.org/reference/modbus_set_response_timeout/)
e [especificações Modbus](https://www.modbus.org/modbus-specifications).
Procedimento: [validação industrial](../validation/industrial.md).

## Tração — protótipo offline da Sprint 13

Implementação C++: `traction.hpp`, `traction.cpp`, `traction_transport.cpp`,
`traction_worker.cpp` e `DgbotSystem`, exportado por pluginlib como
`dgbot_hardware/DgbotSystem`. É um protótipo da fronteira ros2_control/CLP,
**não um driver liberado para o Delta**. `real`/`hybrid` continuam recusados
pelo bringup e supervisor; não existe launch físico de tração nesta entrega.

### Decisão de software e fronteiras

- A cinemática permanece no controlador oficial Mecanum; o backend recebe
  somente quatro referências de junta e fornece posição/velocidade medidas.
  Não assina velocidades, publica TF/odometria nem duplica o broadcaster.
- Uma `SystemInterface` representa os quatro eixos acoplados. Claims parciais,
  juntas extras e interfaces diferentes de `velocity` command e
  `position`/`velocity` state são recusados. A declaração URDF pode ter outra
  ordem: o binding é por nome, na ordem lógica FL, FR, RL, RR.
- O worker é o único proprietário do socket. `read()`/`write()` usam troca
  limitada por `try_lock`; contenção não renova aquisição ou comando. Mesmo
  sem novos snapshots, o consumidor expira a última aquisição. Há controle
  temporal monotônico, mas nenhuma alegação de hard real-time sobre TCP.
- A API `ReadOnlyTcp`, seu parser e seu servidor continuam sem escrita. O
  transporte `TractionTcp` é separado e só expõe os dois blocos fixos abaixo.
  Não há função genérica de escrita, endereço fornecido pelo chamador, DNS,
  varredura, recuperação libmodbus ou reconexão automática.

### Política sintética, schema 1

`traction_synthetic.yaml` exige todas as chaves, rejeita desconhecidas e
duplicadas, e só aceita `mode: synthetic_tcp`,
`map_id: dgbot-traction-synthetic-v1`, `host: 127.0.0.1`, porta 1024–65535 e
unit ID 1. `physical_tcp`, `real`, outro mapa/host e porta privilegiada são
recusados **antes de abrir socket**, inclusive ao instanciar o transporte
diretamente. A porta distribuída é `0`, deliberadamente inválida: cada teste
recebe a porta efêmera do servidor que ele próprio iniciou.

Os campos por junta são escalas de comando, posição e velocidade, sinais
independentes de comando/encoder e velocidade máxima. Decodificação é
`rad = counts * position_scale * encoder_sign` e
`rad/s = raw_velocity * velocity_scale * encoder_sign`; o comando converte
por `raw = round(rad/s / command_scale * command_sign)`. Redução e resolução
devem estar incorporadas uma única vez na escala correspondente. Este formato
não escolhe encoder, modo CiA 402 ou escala de um drive físico.

Os números do arquivo são apenas de teste. Não os promover para operação;
endereço loopback também não autoriza túnel/proxy para hardware. O protocolo
sintético não oferece autenticação e não deve ser exposto em rede industrial.

### Protocolo de ensaio sintético

Endereços abaixo são PDU zero-based **inventados para testes**. Todos os
valores de 32 bits usam MSW primeiro e bytes big-endian; valores assinados são
complemento de dois. Não existem offsets opcionais ou endereços descobertos.

| Bloco/função | Offset em palavras | Campo |
|---|---|---|
| Comando, FC16, endereço 1000, exatamente 17 palavras | 0–1 | Magic `0xd613`, protocolo `1` |
| Comando | 2–3 / 4–5 | Sessão não zero / sequência crescente não zero, u32 |
| Comando | 6 / 7–8 | Opcode: 0 inhibit, 1 enable, 2 velocity / boot do CLP, u32 |
| Comando | 9–16 | Quatro referências i32, FL, FR, RL, RR; enable/inhibit exigem zero |
| Feedback, FC03, endereço 2000, exatamente 34 palavras | 0–2 | Magic, protocolo, versão sintética do programa `0x1301` |
| Feedback | 3–4 / 5–6 / 7–8 | Boot / sessão aplicada / sequência aplicada (ACK), u32 |
| Feedback | 9–10 / 32–33 | Contador de aquisição, repetido no fim; os dois devem coincidir |
| Feedback | 11 | Bits running, permissive, estop asserted, enabled, nessa ordem |
| Feedback | 12–15 | Um status por eixo: bits ready, fault, active; bits desconhecidos recusados |
| Feedback | 16–23 / 24–31 | Quatro posições i32 / quatro velocidades medidas i32 |

No peer de teste, os quatro comandos são aplicados como uma unidade e o
snapshot vem de um mesmo ciclo. FC16 e FC03 **não garantem esse comportamento
em um CLP real**: ele depende de programa, staging/commit e mapa aprovados.
O contador de aquisição representa uma aquisição atual dos **quatro** eixos;
um contador de scan do CLP, sozinho, não comprova atualização dos encoders ou
dos PDO. Na integração física, exigir idade/heartbeat por drive ou mecanismo
equivalente que invalide o conjunto quando um eixo deixar de atualizar.
O contrato físico ainda precisa ser fechado com a automação; os números acima
não devem ser transcritos para o Delta.

### Estados, habilitação e validade

`observing → ready → arming → armed → disarming → ready`, ou `fault` latched.
A partida exige duas aquisições avançando, programa esperado, permissivos,
ausência de E-stop, quatro drives ready/sem fault e outputs desabilitados.
Uma posição estacionária é válida se o contador de aquisição avança. Reboot,
regressão/wrap do contador de amostra e salto de encoder fora do envelope
invalidam a sessão; rollover i32 do encoder é convertido em delta modular.
Não existe reconstrução de estado a partir da referência ou zero de fallback.

Lifecycle ativo **não arma**. A interface de ensaio `drive/set_enabled`
(`std_srvs/srv/SetBool`) solicita enable/inhibit fora do loop de controle.
Enable exige lifecycle ativo, comando zero recente e feedback válido.
`success=true` exige ACK da mesma sessão/sequência e estados de enable dos
quatro drives compatíveis. Inhibit já em `ready` confirma o estado desabilitado
observado e atual; não precisa gerar uma escrita redundante. Pedidos
concorrentes não substituem uma transação pendente; timeout cancela a intenção
por falha/inhibit, sem reportar sucesso antecipado.

Existe no máximo um comando em voo e um vetor mais recente aguardando envio;
nenhum backlog é reproduzido. Cada `write()` aceito pelo buffer cria uma nova
geração, mesmo para valor constante. Se o produtor para, o worker não gera
novas sequências a partir de cache. No peer sintético, só uma sequência nova,
válida e aplicada renova a lease; leitura, duplicata e FC16 sem aplicação não
renovam autorização. ACK perdido produz execução desconhecida e falha, não
retry cego. A validade de feedback depende de avanço da aquisição, não do
instante da resposta TCP ou da publicação ROS.

Vetor não finito, fora do envelope ou que ultrapasse o limite ao quantizar é
rejeitado integralmente, sem clipping individual. O teste integrado desativa
`enforce_command_limits` do controller manager **somente na configuração
temporária da fixture**, para observar essa política sem clipping anterior.
A configuração física futura terá de fechar essa política, rampas, limites
elétricos e reação coordenada com o CLP/drives; não está liberada por isso.

### Falha e observabilidade

Falha de um eixo inibe os quatro. O worker tenta uma única escrita de inhibit
quando possível, encerra o transporte e não reconecta/rearma. Esse envio não
prova parada física; o watchdog local deve funcionar sem o NUC. O peer
sintético modela essa lease e permite ensaiar perda de cliente/ACK/aquisição,
mas não valida a proteção do equipamento real.

`drive/status` (`DiagnosticArray`, volatile/reliable, depth 10, 10 Hz de parede)
publica estado, sessão, ACK, idade da aquisição e `physical_release=false`,
com `hardware_id=synthetic-only`. `on_error` encerra o I/O e preserva o
diagnóstico da falha enquanto não houver cleanup/shutdown/reconfigure.
O consumidor deve expirar o diagnóstico se o processo inteiro parar; header
ROS não é timestamp de aquisição do encoder.

`on_deactivate`/`on_shutdown` não retornam sucesso de confirmação quando o
inhibit não pode ser confirmado. `on_error`/`on_cleanup` liberam recursos ou
tratam lifecycle; seu sucesso não comprova imobilidade. Nova configuração cria
nova sessão e continua desarmada, exigindo feedback atual e rearme explícito.

**Pendente para o AMR:** mapa R/W e programa reais, divisão ROS/CLP aprovada,
modos/PDO dos drives, limites/rampas e tempos medidos, permissivos físicos,
arbitragem exclusiva de I/O com o comissionamento e integração do supervisor
`real` com `/system/arm`/`/system/ready`. O serviço de ensaio não é a interface
operacional de um perfil real liberado. Gates 13C–13E permanecem fechados.
