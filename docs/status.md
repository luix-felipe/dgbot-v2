# Status Vivo do Workspace

Atualizado em 2026-07-18 na branch `refactor/architecture-v2`.

Este arquivo e a entrada para o estado atual de desenvolvimento. Documentos
com data no nome e diretorios de sprint permanecem como snapshots historicos e
podem conter conclusoes que ja foram superadas.

O plano de evolução e os gates entre simulação e hardware estão no
[roadmap vivo](roadmap.md).

## Resumo Executivo

| Estado | Escopo |
| --- | --- |
| Com evidência histórica | Estrutura dos oito pacotes, `sim.launch.py`, correções Jazzy do Nav2, driver OLEI, bancada `real_sensors` e ensaio Mecanum |
| Em andamento | Separação `sim/real/hybrid`, documentação e baseline reproduzível da branch atual |
| Próximo | Contrato de comando/safety, autoridade TF e fonte oficial de odometria |
| Bloqueado | Execução completa neste host, IMU/odometria reais, especificação Modbus/CLP, tração e navegação reais |

"Código existe" não significa "pronto para hardware". Evidências antigas
continuam úteis, mas precisam ser revalidadas quando perfil, branch ou
dependência muda.

## Prontidao por Perfil

| Perfil | Codigo no workspace | Dependencias neste host | Pronto para executar |
| --- | --- | --- | --- |
| Estrutura/base | Oito pacotes detectados pelo `colcon` | ROS 2 Jazzy parcial | Parcial |
| `sim` | Bringup, description, EKF, SLAM e Nav2 configurados | Nav2, `ros_gz`, SLAM e localization ausentes | Nao neste host |
| Sensores reais | OLEI e wrapper da D455 implementados | `realsense2_camera` ausente | Nao neste host |
| Controle mock | Plugin e YAMLs existem, fora do fluxo principal | `ros2_control` ausente | Nao neste host |
| AMR real completo | Arquitetura documentada | Implementacao Modbus/CANopen e safety ausentes | Nao |
| `hybrid` | Somente estrutura de diretorios | Cenario ainda nao definido | Nao |

Use `./tools/ws.bash doctor` para atualizar a leitura das dependencias depois
de qualquer mudanca no host.

## Fluxos Implementados no Repositorio

- `sim.launch.py`: Gazebo, `ros_gz_bridge`, robot state publisher, EKF, SLAM,
  Nav2 e RViz.
- `real_sensors.launch.py`: robot state publisher, OLEI, RealSense e RViz, sem
  tracao.
- Driver OLEI LR-1BS5H: Ethernet/UDP 2368 para `/scan`.
- Correções do Nav2 para Jazzy: implementadas e validadas historicamente; a
  branch atual ainda precisa de revalidação após instalar as dependências.
- Validador Mecanum: publica `/cmd_vel` e mede `/odom`; é uma ferramenta manual,
  não aplica tolerância automática e não deve disputar comando com Nav2.
- Watchdog: prototipo compilavel, ainda nao integrado ao bringup nem adequado
  como gate final de comando.
- `DgbotSystemHardware`: `SystemInterface` mock, ainda nao referenciado pelo
  Xacro principal.

## Bloqueios Antes do Desenvolvimento Integrado

1. Instalar `rosdep` e resolver as dependencias declaradas em `src/`.
2. Fazer build limpo dos oito pacotes e executar todos os testes.
3. Definir uma unica autoridade para `odom -> base_footprint`.
4. Definir se a navegacao consumira `/odom` ou `/odometry/filtered`.
5. Projetar a arbitragem `fontes de comando -> safety -> backend`, eliminando
   publicacao e assinatura do watchdog no mesmo `/cmd_vel`.
6. Validar a geometria Mecanum antes de reutilizar os YAMLs no hardware real.
7. Definir a IMU real; gyro e acelerômetro da D455 estão desativados no launch
   atual e não atendem hoje à localização real planejada.
8. Definir a fronteira entre `ros2_control`, driver Modbus e lógica do CLP,
   apoiada em mapa oficial de registradores.

## Proxima Unidade de Trabalho Recomendada

Preparar e validar o ambiente, sem hardware conectado:

```bash
./tools/ws.bash doctor
rosdep install --from-paths src --ignore-src --rosdistro jazzy -r -y
./tools/ws.bash build
./tools/ws.bash test
```

Depois do baseline verde, a primeira refatoracao funcional recomendada e criar
um contrato de comando sem ambiguidade, com topicos separados para entrada e
saida do safety. Ela também deve fornecer um perfil simulado sem Nav2 para o
validador Mecanum, evitando produtores concorrentes. Essas mudanças devem ser
validadas integralmente em simulação antes de integração Modbus ou acionamento
físico.
