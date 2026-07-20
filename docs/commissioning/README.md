# Commissioning

Commissioning leva uma versão conhecida do workspace até uma execução aceita
em simulação, bancada ou AMR real. Cada etapa deve ter pré-condição, comando,
critério de aceite, evidência e rollback.

## Níveis de Liberação

| Nível | Escopo | Situação |
| --- | --- | --- |
| 0. Workspace | Dependências, build, testes e documentação | Parcial neste host |
| 1. Simulação | Gazebo, TF, sensores, localização e Nav2 | Código existe; revalidação pendente |
| 2. Sensores reais | Chassi/TF, OLEI, D455 e RViz, sem tração | Procedimento disponível |
| 3. I/O industrial sem torque | Leitura Modbus, heartbeat e falhas | Não implementado |
| 4. Rodas suspensas | Safety, sentido, encoder e escala | Não liberado |
| 5. Piso controlado | Teleop limitado, odometria e parada | Não liberado |
| 6. Navegação real | Localização, Nav2 e recuperação | Não liberado |

Não pule níveis. Aprovação de sensores não autoriza movimento, e um teste
histórico não substitui revalidação da branch/commit que será operada.

## Procedimentos Disponíveis

- [Bringup de sensores reais](real_sensors_bringup.md): sobe chassi/TF, LiDAR
  OLEI, RealSense e RViz, sem Gazebo ou tração.
- [Validação visual dos sensores](../validation/real_sensors_bench_visual.md):
  conferência numérica e visual da bancada.
- [Fluxo de desenvolvimento](../development/README.md): nível 0, build e testes.

## Registro Mínimo

Antes de iniciar, anote data, responsáveis, branch/commit, host, perfil,
parâmetros e hardware conectado. Ao encerrar, registre resultado, logs, desvios
e condição final do sistema.

Para qualquer etapa futura com energia de tração, acrescente:

- área isolada e rodas suspensas quando aplicável;
- E-stop físico testado antes do software;
- limites de velocidade/energia;
- observador responsável pela parada;
- rollback que não dependa do ROS.

O [roadmap](../roadmap.md) define os gates ainda necessários. Não existe hoje
um procedimento de commissioning para `real.launch.py`, Modbus, CANopen ou
movimento físico porque essas cadeias não estão implementadas com segurança.
