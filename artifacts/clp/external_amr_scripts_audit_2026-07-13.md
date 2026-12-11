# Auditoria dos Scripts AMR Externos — 2026-07-13

## Objetivo

Registrar a leitura das pastas recebidas de outro time antes de incorporar
qualquer logica ao workspace DGBOT.

A auditoria foi somente leitura. Nenhum arquivo externo foi alterado, movido ou
executado.

## Pastas e Arquivos Auditados

- `/home/dgbot/amr atualizado dgb`
- `/home/dgbot/comandos`
- `/home/dgbot/nuc`
- `/home/dgbot/workspace`
- `/home/dgbot/log`
- `/home/dgbot/LEIAME.txt`
- `/home/dgbot/teste.txt`

## Resultado Geral

Foram encontrados tres contratos Modbus diferentes no material externo. Eles
nao devem ser misturados sem confirmacao da arquitetura real do CLP/acionamento.

## Contrato A — Pacote `amr_clp_bridge`

Origem:

- `/home/dgbot/amr atualizado dgb/workspace/amr_ws.tar.gz`
- pacote `amr_clp_bridge`
- arquivo interno `amr_ws/src/amr_clp_bridge/amr_clp_bridge/mecanum_modbus_node.py`

Modelo:

- CLP como slave Modbus `1`.
- Um registrador seleciona o motor ativo.
- O no ROS 2 assina `/cmd_vel`.
- O no publica status em:
  - `/amr/modbus/motor_status`
  - `/amr/modbus/encoders`
  - `/amr/modbus/speeds`

Registradores principais:

- `0x0000` comando
- `0x0001` modo
- `0x0002` velocidade alvo
- `0x0008` motor selecionado
- `0x0100` flags de status
- `0x0101` velocidade atual
- `0x0106` alarme

Interpretacao:

Este codigo e util como referencia de arquitetura ROS 2, porque mostra uma
ponte `/cmd_vel` -> cinemática Mecanum -> Modbus. Porem ele nao parece bater com
o contrato real confirmado no script `7_teste_motores_real.py`.

## Contrato B — Quatro Slaves Modbus

Origem:

- `/home/dgbot/comandos/7_teste_motores_real.py`

Modelo:

- IP: `192.168.1.5`
- Porta: `502`
- `FL = slave 2`
- `FR = slave 3`
- `RL = slave 4`
- `RR = slave 5`

Registradores principais:

- `0x00` habilitacao Modbus
- `0x01` habilitacao do drive
- `0x02` velocidade de trapezio
- `0x10` alarme
- `0x12` velocidade atual
- `0x13` tensao
- `0x1e` velocidade alvo
- `0x23` control word
- `0x24` status word
- `0x25` modo de trabalho

Control words:

- `0x000F` enable
- `0x0000` disable
- `0x0080` fault reset

Interpretacao:

Este e o contrato mais alinhado com a informacao atual do projeto: quatro
motores/acionamentos como slaves Modbus separados. Deve ser tratado como a
referencia principal para o primeiro no ROS 2 de leitura real.

## Contrato C — Delta ISPSoft com Registradores D200xx

Origem:

- `/home/dgbot/comandos/8_modbus_delta_real.py`

Modelo:

- IP: `192.168.1.5`
- Porta: `502`
- Slave: `1`
- Registradores `D200xx`
- Coil `M100` para enviar velocidades

Registradores principais:

- `D20000`, `D20030`, `D20050`, `D20070`: habilitacao
- `D20006`, `D20036`, `D20056`, `D20076`: velocidades
- `D20001`, `D20031`, `D20051`, `D20071`: alarmes
- `M100`: envio de velocidades

Riscos:

- O script habilita todos os motores automaticamente no inicio.
- A funcao de escrita usa valor absoluto, removendo sinal negativo.
- O proprio cabecalho indica "sem re".
- As funcoes de rotacao horaria e anti-horaria enviam a mesma velocidade para
  todos os motores, o que e suspeito para Mecanum.

Interpretacao:

Pode representar uma tentativa de programa no CLP via ISPSoft, mas nao deve ser
usado como base sem confirmacao do responsavel pela logica do CLP.

## Scripts com Risco de Execucao

Nao executar diretamente sem revisao:

- `/home/dgbot/amr atualizado dgb/instalar.sh`
  - altera APT, sources list e `.bashrc`;
  - instala pacotes;
  - cria configuracoes inseguras de repositorio.
- `/home/dgbot/comandos/7_teste_motores_real.py`
  - habilita motores;
  - escreve velocidades;
  - executa testes reais.
- `/home/dgbot/comandos/8_modbus_delta_real.py`
  - habilita motores automaticamente;
  - escreve velocidades e coil `M100`.
- `/home/dgbot/comandos/4_testar_clp.sh`
  - a parte de leitura e util;
  - no final imprime exemplo de escrita que habilita motor.

## Observacoes de Workspace

- `/home/dgbot/amr atualizado dgb/workspace/amr_ws.tar.gz` e
  `/home/dgbot/workspace/amr_ws.tar.gz` sao o mesmo pacote.
- `/home/dgbot/nuc/workspace/amr_ws.tar.gz` e mais antigo e nao inclui todos os
  pacotes do pacote atualizado.
- `/home/dgbot/log` contem log de `colcon build` executado em `/home/dgbot`, ou
  seja, fora de um workspace ROS 2 isolado. Isso nao deve ser repetido.
- `/home/dgbot/teste.txt` esta vazio.

## Decisao Tecnica Atual

Para a Sprint 5, o caminho mais seguro e seguir pelo contrato B:

```text
NUC ROS 2 -> Modbus TCP -> slaves 2, 3, 4, 5 -> acionamentos/motores
```

Antes de qualquer comando de movimento, o primeiro no do DGBOT deve ser somente
leitura.

## Proximo Teste Seguro

1. Conectar fisicamente o NUC a rede do CLP/acionamentos.
2. Validar conectividade IP com `ping` e porta `502`.
3. Criar/rodar um no ROS 2 de somente leitura.
4. Ler status dos slaves `2`, `3`, `4`, `5`.
5. Publicar os dados em topicos ROS 2.
6. Nao usar `write_register`.
7. Nao habilitar torque.
8. Nao enviar velocidade.

## Criterio Para Avancar

So avancar para escrita Modbus depois que:

- os quatro slaves responderem consistentemente;
- o mapa de registradores for confirmado;
- o E-stop estiver disponivel;
- houver acordo claro sobre enable, stop, fault reset e sentido de giro.
