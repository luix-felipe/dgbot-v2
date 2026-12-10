# Hardware Físico do AMR

Este documento resgata o que estava registrado antes do reinício do workspace.
Ele é a referência documental para o hardware físico nesta nova base; não
restaura drivers, parâmetros ou autorização para movimentar o AMR.

O inventário combina o histórico do commit `faa4ae8` com a identificação
fotográfica recebida em 27/11/2026. Cada item indica o nível de evidência.

## Estado resumido

| Área | Situação herdada | Estado na base atual |
|---|---|---|
| Chassi e rodas Mecanum | Modelo e malhas existiam | Precisam de medição e validação |
| Motores e redutores | Parâmetros configurados no XACRO/YAML | Etiqueta `42AIM30H` fotografada em um conjunto. Redução e demais eixos a verificar |
| CLP Delta AS228P | O planejamento citava AS228T | Frontal fotografado indica AS228P. Código completo, programa e mapa físico pendentes |
| Drives e encoders | Quatro eixos previstos via CANopen/CiA 402 | Tampa de um conjunto marcada CANopen e motor marcado `EN:32768p`. Variante, objetos e feedback a confirmar |
| E-stop e cadeia de potência | Obrigatórios no desenho | Módulo Schmersal PROTECT SRB 301MC visível. Circuito e testes pendentes |
| LiDAR OLEI LR-1BS5H | Observado em bancada | Modelo confirmado pela etiqueta. Firmware, protocolo e revalidação pendentes |
| RealSense D455 | Observada em bancada | Montagem e TF final pendentes |
| IMU física | Nenhuma fonte confirmada | Pendente de seleção e integração |

Em 28/10/2026, o responsável confirmou os modelos OLEI LR-1BS5H e RealSense
D455, ainda com detalhes a confirmar. Isso atualiza a identificação informada,
não as medições/validações herdadas. Firmware, manuais, perfis e calibração
permanecem no [inventário da Sprint 14](validation/sensors-inventory.yaml).
A IMU integrada da D455 é candidata, não fonte já selecionada/aprovada.

Não havia, no histórico, driver Modbus TCP, mapa de registradores confirmado,
comunicação ROS 2 com o CLP, leitura real de encoders, escrita CANopen nem
bringup de tração real. A Sprint 12 adiciona cliente C++ somente leitura e
bancada sintética, sem recuperar um mapa oficial nem validar comunicação com
o CLP físico. Encoders reais, escrita CANopen e tração continuam não
implementados. Veja [Comunicação industrial](architecture/industrial.md).

## Inventário físico resgatado

### Base móvel e tração

| Item | Informação registrada | Evidência | Situação |
|---|---|---|---|
| Locomoção | Quatro rodas Mecanum | URDF/XACRO e malhas | Geometria física precisa ser medida |
| Motor de tração | `42AIM30H`, 100 W, 24–36 V, 4,4 A, **2.500 rpm**, 0,48 N·m, `EN:32768p` | Etiqueta de um motor em foto recebida em 27/11/2026 | Confirmar ficha da variante, significado de `32768p` e identificação dos outros eixos |
| Redutor | Relação 25:1, eficiência 0,85 | YAML antigo | Confirmar relação e eficiência efetiva |
| Saída calculada no legado | 12,57 rad/s e 10,20 N·m por conjunto | Derivada dos 3.000 rpm e da redução/eficiência do YAML antigo | Baseline histórico de software. Limites físicos pendentes |
| Raio da roda | 0,0475 m | Modelo CAD promovido em 18/08/2026 | Medir raio efetivo da roda real sob carga |
| Largura da roda | 0,05188 m | XACRO preservado | Medir e confirmar |
| Wheelbase | 0,453 m | XACRO preservado | Medir entre eixos reais |
| Bitola | aproximadamente 0,5481 m | Média dos centros do CAD promovido; pequena assimetria preservada | Medir entre centros de contato reais |
| Massa do chassi | 45,2 kg | XACRO preservado | Pesar o AMR montado |

As dimensões acima foram consolidadas como baseline do modelo na Sprint 2. Elas
não são calibração física e não devem virar limites de operação ou cálculos de
segurança antes de uma medição registrada no AMR.

A etiqueta informa 2.500 rpm, contra 3.000 rpm no YAML antigo. A combinação
de 0,48 N·m com 2.500 rpm corresponde a cerca de 126 W mecânicos se ambos
forem do mesmo ponto de operação. A etiqueta também lista 100 W. A ficha
da variante deve esclarecer as condições de cada valor. O manual recebido do
conjunto `TZMW04-100-20-C` distingue 2.500 rpm nominais e 3.000 rpm máximos.
Ele descreve encoder absoluto de 15 bits com 32.768 pulsos por volta,
redução 20:1 e roda de 101,6 mm. A redução e o diâmetro divergem dos 25:1
do legado e dos 95 mm nominais do CAD. O código do conjunto montado e a
escala entregue ao CLP continuam pendentes. O manual fornece uma hipótese
para interpretar `EN:32768p` na etiqueta.
[Manual do conjunto Mecanum](datasheets/Mecanum%20Wheel%20User%20Manual%202023.11.30.pdf).

A foto da tampa mostra a marca MOVING e as inscrições `CANopen` e `DB9`.
Identificar a variante do acionamento e vincular manual/EDS a cada eixo pelo
projeto do CLP. As inscrições são evidência de interface anunciada pelo
conjunto fotografado. O barramento em uso, os objetos, a configuração e a
escala de feedback continuam pendentes.

### Rastreio de torque e damping

O histórico não contém aumento do torque nominal. Desde o primeiro YAML
encontrado, o motor permaneceu em `0,48 N·m`; o limite `10,2 N·m` foi calculado
como `0,48 × 25 × 0,85` na saída do redutor. No commit `d9ee51c`, durante a
integração CAD, quem mudou de `0.0` para `10.0` foi o damping das juntas, junto
com parâmetros de atrito do Gazebo.

O movimento observado depois disso usava um controlador de velocidade do
Gazebo, portanto não demonstra que `10,2 N·m` seja torque físico medido nem que
o damping `10.0` seja válido. A descrição neutra volta a damping zero; atrito,
damping e resposta dos atuadores serão calibrados no backend `sim`. O valor de
`10,2 N·m` continua apenas como baseline calculado e não autoriza torque real.

### Controle industrial e potência

| Item | Informação registrada | Situação |
|---|---|---|
| Computador | Intel NUC11TNHi7, Core i7-1165G7, 32 GB RAM dual-channel, informado pelo responsável | Confirmar identificação/SO/armazenamento no destino; alimentação e interfaces ainda não inventariadas |
| CLP | Delta AS228P no frontal. O catálogo Delta lista AS228P-A na família AS228 | Confirmar código completo e firmware. Programa e mapa de I/O pendentes |
| NUC → CLP | Ethernet / Modbus TCP | Cliente somente leitura validado offline na Sprint 12; sem mapa/ensaio físico aprovado |
| CLP → drives | CANopen / CiA 402 | Planejado; modelos dos drives e objetos a confirmar nos manuais aprovados |
| Eixos | Quatro drives, quatro motores e encoders | Feedback, resolução, escala, sentido e falhas ainda não confirmados |
| Segurança física | Schmersal PROTECT SRB 301MC identificado no painel | Diagrama do circuito, função efetiva, rearme e ensaios pendentes |

O desenho de referência é:

```text
ROS 2 no NUC → Modbus TCP → CLP Delta AS228P → CANopen/CiA 402 → 4 eixos → rodas
                         ← estado, encoder, falhas e permissões ←
```

Isso descreve uma arquitetura pretendida, não uma interface industrial já
aprovada. Em especial, ainda não está decidido se a cinemática Mecanum será
calculada no ROS 2, no CLP ou em uma divisão explicitamente especificada entre
ambos.

A Delta documenta Ethernet, Modbus TCP e CANopen na família AS228 e saídas
PNP para o AS228P-A. A identificação do módulo Schmersal é evidência de
inventário. A função de parada na máquina depende do diagrama e do ensaio
do circuito completo.
[Catálogo Delta AS](https://filecenter.deltaww.com/Products/download/06/060301/Catalogue/DELTA_IA-PLC_AS_C_EN_20250107.pdf)
e [manual Schmersal SRB 301MC](https://products.schmersal.com/upload/orig/10/00/20/08/DOC_MAN_MEC_ace-mrl-srb-301mc-br-en-es_SPT-BR_AIN_V2.pdf).

### Sensores físicos

| Item | Evidência histórica | Situação atual |
|---|---|---|
| LiDAR OLEI LR-1BS5H | Driver próprio recebia UDP na porta 2368; `/scan` foi observado perto de 10 Hz em bancada | Revalidar no commit atual; IP, interface e montagem não são configuração reutilizável |
| Intel RealSense D455 | RGB, depth e point cloud foram observados perto de 10 Hz em USB 3 | Revalidar; posição mecânica e TF extrínseca final estão pendentes |
| IMU | Existia apenas sensor simulado | Selecionar sensor físico, driver, frame e política de timestamp |
| LiDAR via `sick_scan_xd` | Não há evidência histórica de equipamento SICK | Só integrar após confirmar o modelo físico compatível |

A foto recebida em 27/11/2026 confirma a marcação `LR-1BS5H`. A ficha desse modelo
informa varredura 2D de 270°, Ethernet de 100 Mb/s, 10–25 Hz e resolução
angular de 0,225°. O alcance de 25 m é especificado para alvos com alta
refletividade. A ficha cita um driver ROS. O pacote, a licença, a versão do
protocolo e a compatibilidade com Jazzy permanecem pendentes.
[Ficha OLEI LR-1BS5H, DSEN-LR-1BS5H-202304](datasheets/LR-1BS5H-DATASHEET.pdf).

Na figura 2, o guia da família LR-1BSXH indica pino 1 para alimentação DC,
pino 3 para `GND` e pinos 2, 4 e 5 sem conexão. O guia identifica os pinos
e deixa as cores dos fios em aberto. A correspondência entre pino e fio no
chicote instalado deve ser confirmada com a alimentação desligada. A ficha
do LR-1BS5H indica 12–30 V DC, faixa mais restrita que os 12–32 V do guia.
[Guia rápido LR-1BSXH](datasheets/20240416081751_7883.pdf).

### Documentação recebida

Os PDFs de `docs/datasheets/` foram identificados em 01/12/2026, incluindo
três referências novas da OLEI. A aplicabilidade depende do modelo e da
revisão instalados.

| Material local | Escopo conferido |
|---|---|
| [Ficha LR-1BS5H](datasheets/LR-1BS5H-DATASHEET.pdf) | Ficha do modelo exato fotografado. Protocolo e firmware continuam em revisão |
| [Manual LR-1BS35](datasheets/LR-1BS_MANUAL.pdf) | `OMEN-1BS35-202012`. A capa restringe o escopo a LR-1BS3/3D/5/5D. A aplicação à variante `H` segue pendente |
| [Guia rápido LR-1BSXH](datasheets/20240416081751_7883.pdf) | `QSCN-LR-1BSXH`. Pinagem por número e descrição de um datagrama de tamanho variável com identificador `0xFAF0`. A seção web cita LR-1BS5D-C1, então a aplicação do formato ao firmware instalado ainda precisa de confirmação |
| [Manual LR-1BS35 de 2024](datasheets/20240416081904_3868.pdf) | `OMEN-1BS35-202404`. A capa lista LR-1BS3/3D/5/5D. A tabela de cores pertence a esses modelos |
| [Protocolo LR-1F/LR-1BS v2.1](datasheets/20240416082058_5048.pdf) | `CPEN-1F/1BS-202404`. Mantém o formato de 1.240 bytes e identificador `0xFEF0010F` usado como referência pelo parser offline |
| [Catálogo Delta AS](datasheets/Delta-AS-Series-PLC-Catalog.pdf) e [manual de hardware Delta](datasheets/AS300_AS200_HM_EN_20180209.pdf) | Ambos incluem AS228P-A. São referências da família do CLP, com o código completo da unidade ainda a confirmar |
| [Manual de integração AS228T](datasheets/Manual_Modbus_TCP_CANopen_AS228T_Mecanum.pdf) | `MAN-AS228T-CANOPEN-001`, rev. 1.0, marcado como uso interno. Inclui exemplos de rede e um mapa de referência para AS228T. O projeto vigente e o mapa do AS228P instalado continuam pendentes |
| [Manual do conjunto Mecanum](datasheets/Mecanum%20Wheel%20User%20Manual%202023.11.30.pdf) | Modelo `TZMW04-100-20-C`. Descreve modos CANopen, objetos e encoder. A equivalência com os quatro conjuntos do AMR e o arquivo EDS ainda precisam de confirmação |
| [Guia de Node ID](datasheets/can-nodeid-guide.pdf) | Nota de parametrização CANopen. Os IDs configurados no AMR ainda precisam ser conferidos no projeto da automação |

O manual do Schmersal SRB 301MC permanece referenciado pelo link do fabricante
na seção de controle industrial e potência.

## O que já estava encaminhado

### Bancada de sensores

Havia um bringup de bancada separado da simulação que iniciava modelo/TF,
LiDAR OLEI, D455 e RViz, sem Gazebo, `ros2_control`, Modbus, CANopen ou
tração. As observações registradas foram:

- `/scan` no frame `laser_frame`, com taxa próxima de 10 Hz;
- RGB, depth e point cloud da D455, também próximos de 10 Hz;
- visualização conjunta no RViz;
- separação explícita entre a bancada real de sensores e a simulação.

Esse resultado é evidência histórica de bancada, não aceite da base atual:
o documento de então não fixou commit para a observação e a montagem final da
câmera ainda não estava definida.

### Baseline simulado atual

O perfil `dgbot_sensors` não representa aceite do hardware físico. Ele recupera
do legado um LiDAR de 270°, 819 amostras, alcance de `0,05–25 m` e `15 Hz`, uma
câmera RGB-D de `640×480`, FOV horizontal `1,518 rad`, alcance de
`0,10–10 m` e `30 Hz`, além de IMU ideal a `50 Hz`. Após a promoção do CAD em
18 de agosto, a pose provisória da carcaça do LiDAR acompanha a nova malha e o
`laser_frame` separado usa eixos REP-103; a montagem física ainda precisa ser
medida.

Na Sprint 14, modelo exato, extrínsecas, intrínsecas, ruído, taxa, interfaces
de rede/USB e timestamps devem ser medidos novamente; nenhum desses parâmetros
simulados deve ser enviado automaticamente a um driver físico.

### Simulação Mecanum

Um ensaio de 9 de julho de 2026 encontrou, em simulação, erro de escala entre
aproximadamente 2,8% e 5,5%, baixo acoplamento entre eixos e sinais coerentes
para avanço, recuo, lateralidade e rotação. O validador ainda publicava direto
em `/cmd_vel`, não tinha resultado pass/fail automático e não deve ser usado
como evidência para tração física.

### Estrutura de software que existia

Havia um mock de `ros2_control` que fazia loopback de comando e estado. Ele
não acessava CLP, drive ou encoder e foi removido junto com a base anterior.
Também existia um watchdog experimental que assinava e publicava no mesmo
`/cmd_vel`; ele foi classificado como inseguro e não será reaproveitado.

## Decisões documentadas para a nova base

| Decisão | Motivo | Consequência |
|---|---|---|
| Nenhum parâmetro herdado é calibração aprovada | Geometria, motor e redução nunca foram medidos no AMR operado | A Sprint 2 consolida o baseline de software; a medição física bloqueia a Sprint 13 |
| O primeiro I/O industrial será somente leitura | Não há mapa de registradores ou lógica do CLP validados | Sprint 12 não habilita torque, escrita ou movimento |
| Safety é independente do ROS | NUC, DDS ou rede podem falhar | E-stop e parada do CLP devem funcionar sem o NUC |
| A saída segura de comando será exclusiva | O watchdog anterior podia consumir seu próprio comando zero | Nav2, teleop e testes não poderão chegar diretamente ao backend |
| OLEI e D455 são evidências de bancada, não integrações correntes | Código e configuração foram removidos no reset | A Sprint 14 revalida ambos antes de reutilizá-los |
| `sick_scan_xd` não será implementado por suposição | O histórico aponta OLEI, não um LiDAR SICK | Confirmar o modelo instalado antes de criar driver/configuração |

## Gates para começar a tração real

1. Inventário físico assinado: motores, drives, encoders, redutores, fonte,
   fusíveis, E-stop, CLP e sensores.
2. Medições registradas de raio, wheelbase, bitola, massa, sentido dos eixos e
   limites mecânicos.
3. Manuais aprovados e tabela de registradores com endereço, tipo, acesso,
   unidade, escala, sinal, endianness, faixa e timeout.
4. Leitura Modbus repetível de heartbeat, permissões, estado e falhas, sem
   habilitar torque.
5. Cadeia de safety testada: E-stop físico, parada do CLP, timeout de processo,
   timeout de rede, reset explícito e saída de comando zero.
6. Ensaio com rodas suspensas, velocidade/energia limitadas, área isolada,
   observador e rollback independente do ROS.
7. Só então, ensaio de baixa velocidade no piso controlado.

## Informações para integração física — Sprints 12 a 14

Programa, mapa, rede e documentação de tração/safety bloqueiam o aceite físico
da Sprint 12, não o desenvolvimento da bancada sintética. A seleção e a
montagem dos sensores pertencem à Sprint 14.

| Informação | Fonte necessária |
|---|---|
| Modelo e manual dos quatro drives | Documentação do fabricante e inspeção do painel |
| Programa, versão e mapa do CLP | Responsável pelo CLP/automação |
| Endereços Modbus e objetos CANopen | Tabela oficial revisada |
| Encoder, relação e limites de cada eixo | Datasheet e ensaio sem torque |
| Diagrama de potência, E-stop e permissões | Projeto elétrico aprovado |
| Modelo físico final do LiDAR e da IMU | Inspeção do AMR e nota técnica |
| Montagem final da D455 | Desenho mecânico e medição da extrínseca |

## Rastreabilidade

Fontes históricas consolidadas: `docs/hardware/README.md`, orientação de CLP
de 2026-07-08, documentos de safety e commissioning, contratos de interface,
validação Mecanum de 2026-07-09 e validação de sensores em bancada. Todos
pertencem ao commit `faa4ae8` e devem ser consultados como registro histórico,
não como configuração operacional.
