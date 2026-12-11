# Contrato Inicial ROS 2 -> CLP/Modbus -> CANopen

## Objetivo

Definir a interface entre o Intel NUC rodando ROS 2 e o CLP/controle industrial
antes de implementar comandos reais de movimento.

Este documento e um contrato de trabalho. Campos marcados como `TBD` precisam
ser confirmados com o responsavel pelo CLP, manual do drive ou testes de bancada
antes de acionar motores reais.

Referencias de hardware Delta AS:

```text
docs/hardware/delta_as_series_references.md
```

## Arquitetura de Comunicacao

```text
Nav2 / teleop / validador
  -> comando ROS 2
  -> camada de safety/intertravamento
  -> no ROS 2 de interface Modbus
  -> CLP via Modbus TCP
  -> logica do CLP
  -> drives/motores via CANopen

CLP / drives
  -> status, falhas, velocidades, posicoes
  -> leitura Modbus TCP
  -> no ROS 2 de interface Modbus
  -> topicos ROS 2 de estado/odometria
```

O codigo Python/C++ roda no NUC como no ROS 2. Ele nao e carregado dentro do CLP.

## Camadas ROS 2 Previstas

### 1. Gerador de comando

Possiveis origens:

- `teleop_twist_keyboard`;
- Nav2;
- `mecanum_motion_validator`;
- no de teste discreto: frente, tras, parada, esquerda e direita.

Saida prevista:

- `geometry_msgs/Twist`, preferencialmente mantendo a API baseada em `/cmd_vel`.

### 2. Safety e intertravamento

Responsabilidades:

- impedir frente e tras simultaneos;
- impedir esquerda e direita simultaneos;
- aplicar parada segura quando nao houver comando valido;
- aplicar timeout/watchdog;
- futuramente respeitar E-stop e falhas do CLP.

### 3. Interface Modbus

Responsabilidades:

- receber comando ROS 2 ja validado;
- converter comando para registradores Modbus;
- escrever comando, velocidade e/ou posicao no CLP;
- ler status, falhas, velocidade real e posicao;
- publicar retorno para o ROS 2.

## Modos de Comando

Ainda existem duas possibilidades tecnicas:

### Opcao A - Comando discreto

O ROS 2 envia codigos de movimento para o CLP.

Exemplo conceitual:

| Movimento | Valor |
| --- | ---: |
| parada | `0` |
| frente | `1` |
| tras | `2` |
| esquerda | `3` |
| direita | `4` |

Vantagem:

- mais simples para primeira bancada;
- deixa a logica mecanum no CLP.

Risco:

- menos integrado ao Nav2, que naturalmente gera `cmd_vel` continuo.

### Opcao B - Comando continuo

O ROS 2 envia `vx`, `vy` e `wz`, ou as quatro velocidades de roda.

Vantagem:

- mais compativel com Nav2 e `ros2_control`;
- permite controle mais fino.

Risco:

- exige contrato claro de escala, sinal, unidade e saturacao.

## Decisao Atual de Implementacao

Atualizacao de 2026-07-09:

O alvo atual confirmado passa a ser comunicacao com quatro motores/acionamentos
como slaves Modbus separados, conforme auditoria do script
`7_teste_motores_real.py`.

| Roda | Slave Modbus |
| --- | ---: |
| `FL` | `2` |
| `FR` | `3` |
| `RL` | `4` |
| `RR` | `5` |

O modelo `slave=1` com selecao de motor por registrador permanece como
referencia historica, mas nao sera usado como base principal neste momento.

Para a primeira etapa real:

```text
foco: parada, frente e tras
velocidade: baixa
ambiente: bancada / rodas suspensas
objetivo: validar escrita/leitura Modbus sem conflito de comandos
```

Esquerda, direita, rotacao e integracao com Nav2 entram depois da validacao
segura de frente/tras/parada.

## Intertravamento Direcional

Frente e tras sao mutuamente exclusivos:

```text
frente ativo -> tras inativo
tras ativo   -> frente inativo
parada       -> frente inativo e tras inativo
```

Esse intertravamento deve existir em duas camadas:

- ROS 2, antes de escrever Modbus;
- CLP, como protecao final.

## Inversao de Sentido

A frase "mudar o sentido do giro sem parar o motor" precisa ser tratada como
transicao controlada, nao como comando simultaneo.

Interpretacao segura inicial:

```text
sentido atual -> rampa ate zero -> novo sentido -> rampa ate velocidade alvo
```

Pendente confirmar:

- se o drive permite inversao com torque habilitado;
- tempo de rampa;
- limite de corrente/torque;
- comportamento CANopen esperado;
- se a rampa sera responsabilidade do CLP ou do drive.

## Registradores

Registradores citados na documentacao anterior do modelo `slave=1`:

| Faixa | Uso previsto | Estado |
| --- | --- | --- |
| `D1000-D1003` | comandos/watchdog | `TBD` |
| `D1010-D1089` | comandos/status dos eixos | `TBD` |
| `D1500-D1589` | heartbeat/status/retorno | `TBD` |

Registradores confirmados como referencia atual do script de quatro slaves:

| Nome | Endereco | Uso |
| --- | ---: | --- |
| `REG_MODBUS_EN` | `0x00` | habilitacao Modbus |
| `REG_DRV_EN` | `0x01` | habilitacao do drive |
| `REG_TRAP_SPD` | `0x02` | velocidade de perfil |
| `REG_ALARM` | `0x10` | alarme |
| `REG_ACT_SPD` | `0x12` | velocidade atual |
| `REG_VOLTAGE` | `0x13` | tensao |
| `REG_SPD_TARGET` | `0x1e` | velocidade alvo |
| `REG_CTRL_WORD` | `0x23` | control word |
| `REG_STAT_WORD` | `0x24` | status word |
| `REG_WORK_MODE` | `0x25` | modo de operacao |

Itens a confirmar:

- endereco Modbus real equivalente a cada `D`;
- se os enderecos sao base 0 ou base 1;
- se o comando usa coil, discrete input, input register ou holding register;
- escala de velocidade;
- unidade de posicao;
- signed/unsigned;
- endianess e ordem de words;
- registrador de ACK;
- registrador de erro/falha;
- registrador de enable/disable.

## Topicos ROS 2 Propostos

Topicos de comando:

| Topico | Tipo | Funcao |
| --- | --- | --- |
| `/cmd_vel` | `geometry_msgs/msg/Twist` | API principal de velocidade |
| `/cmd_vel_safe` | `geometry_msgs/msg/Twist` | comando apos safety/intertravamento |
| `/industrial_motion_command` | `TBD` | comando discreto opcional |

Topicos de retorno:

| Topico | Tipo | Funcao |
| --- | --- | --- |
| `/industrial/status` | `TBD` | status geral do CLP |
| `/industrial/faults` | `TBD` | falhas ativas |
| `/industrial/wheel_states` | `TBD` | velocidades/posicoes reais |
| `/odom` ou `/odometry/filtered` | `nav_msgs/msg/Odometry` | odometria para navegacao |

## Sequencia de Implementacao Segura

1. Confirmar IP real e resposta dos slaves `2`, `3`, `4`, `5`.
2. Criar no Modbus somente leitura.
3. Ler status, alarmes, velocidades e tensoes sem movimento.
4. Confirmar semantica de `REG_CTRL_WORD` e `REG_WORK_MODE`.
5. Escrever comando de parada.
6. Habilitar drive somente sob parametro explicito e checklist seguro.
7. Testar frente com baixa velocidade e rodas suspensas.
8. Testar tras com baixa velocidade e rodas suspensas.
9. Testar transicao frente <-> tras com rampa confirmada.
10. Adicionar esquerda/direita.
11. Adicionar rotacao.
12. Integrar com `/cmd_vel_safe`.
13. Integrar com Nav2.

## Criterios de Aceite da Primeira Bancada

- conexao Modbus TCP estavel;
- leitura de status sem perda;
- heartbeat funcional;
- timeout detectado corretamente;
- comando de parada sempre prevalece;
- frente e tras nunca ativos simultaneamente;
- CLP retorna ACK/status coerente;
- nenhum movimento ocorre sem enable explicito e condicao segura.

## Perguntas em Aberto

- O equipamento em `192.168.1.5` e CLP, gateway Modbus/CANopen ou drive com
  multiplos slaves?
- Quem calcula a cinematica Mecanum no modo final: ROS 2 ou controlador externo?
- O Nav2 enviara `cmd_vel` continuo para a interface industrial ou passara por
  um tradutor discreto?
- Quais registradores exatos controlam sentido, velocidade, posicao e enable?
- Qual e o comportamento esperado em perda de comunicacao?
- Como o E-stop fisico sera exposto para o ROS 2?
