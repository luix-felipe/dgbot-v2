# Comunicação industrial somente leitura — Sprint 12

O perfil de comissionamento observa dados, não controla rodas. O modelo alvo
continua NUC -> Modbus TCP -> Delta AS228T -> CANopen/CiA 402 -> quatro drives.
Nenhum endereço do CLP ou objeto dos drives foi inferido dessa arquitetura.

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
com os perfis da Sprint 11. Configuração do monitor é imutável; mudar destino,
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
