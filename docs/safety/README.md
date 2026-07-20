# Safety

Safety é um gate transversal, não uma etapa opcional no fim do projeto. Todo
perfil que possa atingir atuadores reais deve falhar para parada mesmo com NUC,
ROS 2 ou rede indisponíveis.

## Estado Atual: Não Operacional

Existe um protótipo `dgbot_safety/watchdog`, mas ele:

- assina `/cmd_vel` e publica zero no mesmo tópico;
- pode receber o próprio zero como um comando novo;
- desarma automaticamente ao receber uma mensagem;
- publica `/emergency_stop` sem consumidor final integrado;
- não está no bringup e não conversa com E-stop físico ou CLP.

Por isso ele não deve ser iniciado como proteção nem conectado a hardware. Sua
existência prova apenas uma ideia de timeout, não uma função de segurança.

## Cadeia Alvo

```text
Nav2 / teleop / teste
         -> arbitragem e prioridade
         -> limites + estado + E-stop + timeout
         -> comando seguro único
         -> backend simulado ou industrial
```

O detalhamento e os nomes propostos estão nos
[contratos de interfaces](../architecture/interface_contracts.md#contrato-de-comando-alvo).

## Requisitos Mínimos

- entradas e saída em tópicos diferentes;
- prioridade, timeout e dono definidos para cada fonte;
- E-stop latched e reset explícito sob condição segura;
- limites de velocidade/aceleração e rejeição de dados inválidos;
- parada independente do ROS no CLP/cadeia física;
- feedback de estado, falha e permissão de movimento;
- teste de queda de nó, rede, sensor, CLP e drive;
- nenhum teleop, validador ou Nav2 contorna o gate.

## Como Inspecionar Sem Acionar

```bash
ros2 topic list -t | rg 'cmd_vel|emergency|estop|safety'
ros2 topic info --verbose /cmd_vel
ros2 node list | rg 'watchdog|safety|collision'
```

Não publique `Twist`, não altere lifecycle e não execute o watchdog no AMR
real. A próxima entrega deste domínio deve começar por testes unitários e em
simulação da arbitragem, antes de qualquer integração Modbus.

## Gate Para Hardware

Tração só pode avançar quando E-stop físico, fail-safe do CLP, timeout de
comunicação, reset de falha e parada por zero tiverem evidência reproduzível
com rodas suspensas. Consulte o [roadmap](../roadmap.md) e
[hardware](../hardware/README.md).
