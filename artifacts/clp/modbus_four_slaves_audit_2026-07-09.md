# Auditoria Modbus - Quatro Motores como Slaves

## Contexto

Data: 2026-07-09.

Origem analisada:

```text
/home/dgbot/modbus DGBOT/comandos/7_teste_motores_real.py
```

Esse script foi recebido de uma colega e representa a informacao mais atual
sobre a comunicacao real de tracao.

## Decisao Tecnica

O caminho atual da Sprint 5 passa a considerar quatro acionamentos/motores como
slaves Modbus separados:

| Roda | Slave Modbus |
| --- | ---: |
| `FL` | `2` |
| `FR` | `3` |
| `RL` | `4` |
| `RR` | `5` |

O modelo antigo `NUC -> CLP slave 1 -> seleciona motor por registrador` foi
mantido apenas como referencia historica. Ele aparece no pacote `amr_clp_bridge`
do pendrive, mas nao e o alvo atual confirmado.

## Rede

Configuracao encontrada no script:

```python
CLP_IP = "192.168.1.5"
CLP_PORT = 502
```

Pendente confirmar em bancada:

- IP real atual do gateway/CLP/controlador;
- se a porta Modbus TCP permanece `502`;
- se todos os slaves `2`, `3`, `4`, `5` respondem no mesmo IP.

## Registradores Usados

| Nome no script | Endereco | Uso |
| --- | ---: | --- |
| `REG_MODBUS_EN` | `0x00` | habilitacao Modbus |
| `REG_DRV_EN` | `0x01` | habilitacao do drive |
| `REG_TRAP_SPD` | `0x02` | velocidade trapezoidal/perfil |
| `REG_ALARM` | `0x10` | alarme |
| `REG_ACT_SPD` | `0x12` | velocidade atual |
| `REG_VOLTAGE` | `0x13` | tensao |
| `REG_SPD_TARGET` | `0x1e` | velocidade alvo |
| `REG_CTRL_WORD` | `0x23` | control word |
| `REG_STAT_WORD` | `0x24` | status word |
| `REG_WORK_MODE` | `0x25` | modo de operacao |

Control words:

| Nome | Valor | Uso |
| --- | ---: | --- |
| `CW_ENABLE` | `0x000F` | habilitar drive |
| `CW_DISABLE` | `0x0000` | desabilitar drive |
| `CW_FAULT_RESET` | `0x0080` | reset de falha |

## Sequencia de Enable Encontrada

Para cada motor:

```text
REG_MODBUS_EN = 1
REG_DRV_EN = 1
REG_WORK_MODE = 3
REG_CTRL_WORD = 0x000F
```

Interpretacao:

- `REG_WORK_MODE = 3` indica modo velocidade.
- `REG_CTRL_WORD = 0x000F` segue a ideia de habilitacao de drive no estilo
  CiA 402, mas isso ainda precisa ser confirmado no manual do acionamento.

## Comando de Velocidade

O script escreve RPM alvo em:

```text
REG_SPD_TARGET = 0x1e
```

O valor e tratado como inteiro signed de 16 bits:

```python
client.write_register(reg, int(value) & 0xFFFF, slave=slave)
```

Isso permite enviar RPM negativos usando complemento de dois.

## Leitura de Status

O script le:

```text
REG_ACT_SPD    = 0x12
REG_VOLTAGE    = 0x13
REG_STAT_WORD  = 0x24
REG_ALARM      = 0x10
```

Escalas aplicadas no script:

| Grandeza | Conversao |
| --- | --- |
| velocidade atual | `raw / 10.0` RPM |
| tensao | `raw / 327.0` V |
| falha | `REG_STAT_WORD & 0x0008` |

## Cinematica Mecanum Encontrada

Parametros no script:

```python
MAX_RPM = 3000
WHEEL_CIRC = 0.3192
GEAR_RATIO = 20
WHEEL_LX = 0.30
WHEEL_LY = 0.25
```

Conversao:

```text
rpm = (mps / WHEEL_CIRC) * 60.0 * GEAR_RATIO
```

Equacoes usadas:

```python
fl =  vx - vy - l * wz
fr = -(vx + vy + l * wz)
rl =  vx + vy - l * wz
rr = -(vx - vy + l * wz)
```

Observacao:

- `FR` e `RR` sao invertidos no script.
- Isso e coerente com a possibilidade de montagem espelhada dos motores, mas
  deve ser validado com rodas suspensas antes de movimento no chao.

## Riscos Identificados

- O script original e interativo e pode enviar movimento real imediatamente.
- Nao ha camada ROS 2 de safety/intertravamento.
- Nao ha watchdog explicito de comunicacao.
- Nao ha E-stop integrado ao ROS 2.
- `enable_all()` habilita todos os motores sem checar estado seguro externo.
- `test_single()` inverte de `+300 RPM` para `-300 RPM` apos `2s`, sem rampa
  explicita no codigo Python.
- A rampa pode estar no drive, mas isso precisa ser confirmado.

## O Que Deve Ser Aproveitado

Do script, podemos reaproveitar como referencia:

- mapa de slaves;
- mapa de registradores;
- sequencia de enable;
- leitura de status;
- conversao signed 16 bits;
- sinais da cinemática mecanum;
- escalas iniciais de velocidade e tensao.

## O Que Nao Deve Ser Copiado Diretamente

Nao copiar diretamente para operacao real:

- menu interativo;
- comandos de movimento sem camada de safety;
- enable automatico sem checklist;
- inversao direta de velocidade sem validar rampa;
- IP fixo sem arquivo de configuracao;
- ausencia de diagnosticos ROS 2 estruturados.

## Estrategia Recomendada para o DGBOT

Primeiro no ROS 2:

```text
dgbot_modbus_probe
  -> conecta em 192.168.1.5:502
  -> le slaves 2,3,4,5
  -> publica/loga status
  -> nao escreve nada
```

Depois:

```text
dgbot_modbus_driver
  -> escreve apenas stop
  -> valida ACK/status
  -> habilita motor somente sob parametro explicito
  -> implementa frente/tras com baixa velocidade e rodas suspensas
```

## Proxima Etapa Segura

Criar um no ou script ROS 2 de **somente leitura** que:

- tenta conectar ao IP configurado;
- le `REG_STAT_WORD`, `REG_ALARM`, `REG_ACT_SPD` e `REG_VOLTAGE`;
- imprime status de `FL`, `FR`, `RL`, `RR`;
- nao chama `write_register`;
- nao habilita drive;
- nao move motor.

Esse sera o primeiro teste real da Sprint 5.
