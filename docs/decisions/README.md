# Decisões Técnicas

Este diretório registra decisões que afetam arquitetura, segurança, hardware
ou operação. Uma preferência antiga não vira contrato apenas por aparecer em
uma sprint: ela precisa de contexto, alternativas, consequência e evidência.

## Formato ADR

Use um arquivo por decisão, com nome `NNNN-titulo-curto.md`, baseado no
[template](adr_template.md). Estados permitidos:

- `Proposta`: em discussão, ainda não orienta integração;
- `Aceita`: decisão vigente e sustentada por evidência;
- `Substituída`: preservada como histórico e ligada à sucessora;
- `Rejeitada`: avaliada e não adotada.

Uma ADR deve responder:

- qual problema e escopo estão sendo resolvidos;
- quais alternativas foram consideradas;
- qual decisão foi tomada, por quem e quando;
- quais riscos, custos e consequências foram aceitos;
- como verificar a decisão e quais documentos/códigos ela altera.

## Base Técnica Herdada

| Tema | Direção atual | Situação |
| --- | --- | --- |
| Plataforma | ROS 2 Jazzy, Ubuntu 24.04, Gazebo Harmonic, `ros_gz`, Ogre2 | Aplicada no workspace |
| Computação | Intel NUC no AMR | Alvo físico do projeto |
| Mobilidade | Base Mecanum | Aplicada no URDF/simulação; geometria precisa ser medida |
| LiDAR | OLEI LR-1BS5H via Ethernet | Driver e bancada existem |
| Controle | `ros2_control` como abstração desejada | Mock existe; fronteira com Modbus/CLP continua aberta |
| Planta industrial | Delta AS228T e drives via CANopen/CiA 402 | Arquitetura alvo; registradores e objetos não confirmados |
| Localização | EKF + LiDAR + odometria + IMU | Somente perfil sim; fonte real de IMU ainda indefinida |

Essa tabela resume direção, não substitui ADR nem manual. Dados como endereço
`D*`, word order, escala, modo PV e objeto `60FFh` são hipóteses até que manual,
versão e páginas de origem estejam registrados em `docs/references.md`.

## ADRs Prioritárias a Criar

1. nomes e semântica da cadeia `fontes -> arbitragem -> safety -> backend`;
2. autoridade de `odom -> base_footprint` e odometria oficial do Nav2;
3. fronteira entre `ros2_control`, cliente Modbus e lógica Mecanum no CLP;
4. autoridade TF e calibração da RealSense;
5. fonte de IMU e estratégia de localização real;
6. política de E-stop, latch, reset e fail-safe;
7. licença do workspace.

As decisões abertas também estão consolidadas nos
[contratos de interfaces](../architecture/interface_contracts.md) e no
[roadmap](../roadmap.md).
