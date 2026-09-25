# Segurança lógica e autoridade de comando — Sprint 10

`dgbot_safety` é a autoridade única de velocidade da base. O nó C++
`command_safety` reúne arbitragem e barreira final no mesmo processo e publica
o único fluxo autorizado em `/cmd_vel/safe`.

```text
/cmd_vel/nav -----\
/cmd_vel/teleop ---+--> validação + prioridade + watchdog --> /cmd_vel/safe
/cmd_vel/test ----/                    ^
                              E-stop e habilitação
```

O controlador Mecanum continua sendo o único consumidor que escreve nas
interfaces de juntas. Nav2, teleop e validadores publicam intenções distintas;
nenhum deles acessa o backend ou a saída segura diretamente.

## Fontes e arbitragem

| Fonte | Prioridade | Timeout ROS | Uso |
|---|---:|---:|---|
| `/cmd_vel/test` | 300 | 0,25 s | somente gates com `allow_test_source=true` |
| `/cmd_vel/teleop` | 200 | 0,25 s | operação manual futura |
| `/cmd_vel/nav` | 100 | 0,30 s | saída aprovada da proteção específica do Nav2 |

Todas usam `geometry_msgs/msg/TwistStamped`, QoS reliable depth 10,
`header.frame_id=base_footprint` e timestamp não nulo. O nó rejeita valores
não finitos, movimento fora do plano, velocidade linear resultante acima de
`0,20 m/s`, yaw acima de `0,50 rad/s`, mensagens vencidas ou mais de `0,05 s`
no futuro. Um watchdog monotônico adicional de `0,35 s` continua válido mesmo
se `/clock` congelar.

Ausência de fonte válida produz zero a 50 Hz. Uma fonte mais prioritária só
domina enquanto permanecer válida; ao expirar, a próxima fonte válida pode ser
selecionada. Desabilitar, resetar ou detectar falha apaga todas as intenções,
portanto a retomada sempre exige mensagem nova.

## E-stop lógico e autoridade

`/safety/estop` usa `std_msgs/msg/Bool`, reliable, transient-local, depth 1.
`true` trava a saída e limpa comandos. `false` não libera movimento:
`/safety/reset` (`std_srvs/srv/Trigger`) precisa ser chamado e só tem sucesso
com entrada inativa, heartbeat válido quando exigido e nenhum publisher
externo de `/cmd_vel/safe`.

`/safety/set_enabled` (`std_srvs/srv/SetBool`) é apenas habilitação
operacional. Não remove latch. `/safety/status` publica
`diagnostic_msgs/msg/DiagnosticArray` com fonte selecionada, razão de inibição,
estado do latch, contagem de publishers externos e contadores aceitos/rejeitados.

O nó audita o grafo DDS a cada 200 ms. Qualquer segundo endpoint publicador de
`/cmd_vel/safe`, inclusive outro processo com o mesmo nome ROS, gera falha
latched. O teste estático do pacote também impede novos publishers de produção
nesse tópico.

## Perfis

- Normal/simulação: fonte de teste bloqueada; heartbeat físico não exigido.
- Validação isolada: fonte de teste habilitada explicitamente.
- Hardware real futuro: deverá exigir heartbeat físico e integrar permissivos
  do CLP/relé/STO; esse perfil ainda não existe.

Esta camada é defesa de software, não função de segurança certificada. Ela não
substitui E-stop físico, relé de segurança, STO dos drives, análise de risco,
CLP ou validação NR-12. Nenhuma escrita em hardware industrial é autorizada
pela Sprint 10.
