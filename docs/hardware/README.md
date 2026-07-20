# Hardware

Este domínio cobre a fronteira entre ROS 2 e o AMR físico: motores, redutores,
rodas Mecanum, CLP Delta AS228T, drives, encoders, alimentação e interfaces de
comunicação.

## Estado Atual

| Camada | O que existe | Prontidão |
| --- | --- | --- |
| Modelo físico | Parâmetros de motor, redução e geometria no workspace | Precisa de medição e consolidação |
| `ros2_control` | `DgbotSystemHardware` mock e YAMLs sim/real | Fora do fluxo principal; sem I/O industrial |
| Simulação | Plugin `MecanumDrive` do Gazebo | Usado pelo `sim.launch.py` |
| Modbus TCP | Arquitetura NUC → CLP documentada | Sem driver e sem mapa de registradores validado |
| CANopen/CiA 402 | Arquitetura CLP → quatro drives documentada | Planejada no CLP, sem cadeia executável aqui |
| Tração real | Não existe bringup operacional | Bloqueada por safety, especificação e testes |

O mock atual faz loopback de comando/estado; ele não prova comunicação com CLP,
drive ou encoder. Os YAMLs também não devem ser tratados como calibração: a
semissoma geométrica configurada diverge hoje da geometria derivada do Xacro.

## Arquivos Principais

- `src/dgbot_hardware/include/` e `src/dgbot_hardware/src/`: plugin mock.
- `src/dgbot_hardware/dgbot_hardware.xml`: exportação do plugin.
- `src/dgbot_hardware/config/hardware_params.yaml`: motor e redução.
- `src/dgbot_bringup/config/real/ros2_control.yaml`: configuração reservada ao
  perfil real futuro.
- [Orientação de controle via CLP](professor_clp_motion_guidance_2026-07-08.md):
  requisitos e sequência recomendada para a integração industrial.

## Sequência Segura de Implementação

1. obter o mapa oficial de registradores e a lógica do CLP;
2. decidir a fronteira entre `ros2_control`, Modbus e cinemática no CLP;
3. implementar leitura de heartbeat, estado e falhas, sem torque;
4. integrar arbitragem, E-stop e fail-safe independentes do ROS;
5. validar sentido, encoder e escala com rodas suspensas;
6. somente depois testar baixa velocidade em área isolada.

Cada registrador deve ter endereço, tipo, sinal, endianness, escala, unidade,
acesso, faixa e comportamento de timeout. Até essa tabela existir, não devem
ser adicionados exemplos de escrita Modbus ou comandos de movimento.

## Diagnóstico Sem Movimento

Depois de um perfil mock futuro estar ativo, estes comandos apenas inspecionam
o `controller_manager`:

```bash
ros2 control list_controllers
ros2 control list_hardware_components
ros2 control list_hardware_interfaces
ros2 topic info --verbose /joint_states
```

No estado atual, ausência desses serviços é esperada no `sim.launch.py`, que
usa o plugin do Gazebo diretamente. Consulte também os
[contratos de interfaces](../architecture/interface_contracts.md) e a
[referência de terminal](../development/terminal_reference.md).

## Gates Antes da Tração Real

- geometria, raio, relação e unidades medidos;
- E-stop físico e parada do CLP testados sem depender do NUC;
- timeout de rede, processo e comando comprovado;
- reset de falha explícito, nunca automático por mensagem nova;
- rodas suspensas, área isolada, limite de velocidade e observador;
- procedimento de rollback e evidência em `docs/validation/`.
