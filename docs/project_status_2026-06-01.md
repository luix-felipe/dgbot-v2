# Status Geral do Projeto — 2026-06-01

> **Snapshot de 2026-06-01.** Este relato foi preservado como evidência e pode
> conter bloqueios superados ou decisões revistas. Para operação e planejamento
> use o [status vivo](status.md) e o [roadmap atual](roadmap.md).

## Atualizacao — 2026-06-23

A Sprint 3 foi fechada como concluida com pendencias controladas.

Evidencias novas:

- SLAM publica `/map`.
- LiDAR simulado publica `/scan` com ranges validos.
- Mapa inicial salvo em `maps/factory_floor.yaml` e `maps/factory_floor.pgm`.
- Nav2 Jazzy destravado com `bt_navigator` e `docking_server`.
- `/navigate_to_pose` possui servidor em `/bt_navigator`.
- Goal A -> B enviado pelo RViz foi executado e o robo se moveu.

Pendencias movidas para Sprint 4:

- validacao automatica e precisa da base mecanum;
- investigacao da possivel parede invisivel nos costmaps;
- refinamento do mapa `factory_floor`;
- testes de controle fino antes de confiar no Nav2 para trajetorias maiores.

Estado atualizado da Sprint 3:

```text
Sprint 3 — Concluida com pendencias controladas
```

## Resumo Executivo

O DGBOT saiu da fase puramente simulada e ja possui a primeira camada real de
percepcao funcionando em bancada.

Estado atual:

- infraestrutura ROS 2 Jazzy/Gazebo Harmonic organizada;
- robo simulado funcional com Mecanum, sensores simulados, EKF e SLAM;
- LiDAR OLEI LR-1BS5H real integrado via driver ROS 2 proprio;
- RealSense D455 real integrada via `realsense2_camera`;
- bringup real de sensores funcionando sem Gazebo;
- Nav2 simulado pausado com bloqueador conhecido no `bt_navigator`;
- Modbus/CANopen ainda nao iniciado em codigo;
- tracao real ainda nao iniciada.

## Percentual Estimado

Estimativa por roadmap, considerando as sprints com peso semelhante:

```text
Progresso global aproximado: 40%
```

Estimativa de prontidao para operacao real completa do AMR:

```text
Prontidao operacional real aproximada: 30-35%
```

A diferenca existe porque sensores reais ja evoluiram bastante, mas os blocos
mais criticos para operacao industrial ainda estao por vir: Modbus/CANopen,
tracao real, safety industrial e navegacao real.

## Progresso Por Sprint

| Sprint | Tema | Estado | Progresso |
| --- | --- | --- | --- |
| 0 | Infraestrutura Base | Concluida | 100% |
| 1 | Cinematica Mecanum + ros2_control | Concluida | 100% |
| 2 | Sensores Simulados + EKF | Concluida | 100% |
| 3 | SLAM 2D + Nav2 Base | Em validacao final | 70% |
| 4 | Arquitetura Hibrida SIM/REAL | Parcial | 35% |
| 5 | Comunicacao Industrial | Planejada | 10% |
| 6 | Tracao Real | Planejada | 5% |
| 7 | Sensores Reais | Em validacao final, bloqueada por mecanica | 85% |
| 8 | Localizacao Real | Planejada | 10% |
| 9 | Navegacao Autonoma Real | Planejada | 0% |
| 10 | Seguranca Industrial | Prototipo inicial | 15% |
| 11 | Cloud + Telemetria | Planejada | 0% |
| 12 | Comissionamento Final | Planejada | 0% |

## Estado Por Dominio

### Infraestrutura

Estado: consolidada.

- Workspace ROS 2 organizado.
- Estrutura de pacotes principal criada.
- Separacao documental por dominio criada.
- Build e execucao basica em ROS 2 funcionando.

### Simulacao

Estado: funcional, mas Nav2 ainda precisa fechamento.

- `sim.launch.py` centralizado em `dgbot_bringup`.
- Gazebo Harmonic com `ros_gz`.
- LiDAR simulado corrigido com Ogre2.
- EKF e SLAM ativos.
- Nav2 parcialmente corrigido para Jazzy.

Bloqueador atual:

```text
bt_navigator: ID [ComputePathToPose] already registered
```

Hipotese registrada: lista manual `plugin_lib_names` duplicando plugins BT no
Nav2 Jazzy.

### Sensores Reais

Estado: validado em bancada, aguardando TF final da camera.

- OLEI LR-1BS5H real publica `/scan` a cerca de 10 Hz.
- RealSense D455 publica RGB, depth e point cloud.
- `real_sensors.launch.py` sobe chassi/TF, LiDAR, camera e RViz sem Gazebo.
- Bancada visual aprovada no RViz.

Pendente:

- posicao mecanica final da RealSense;
- calibracao extrinseca final da camera;
- politica final de TF da camera: driver, URDF ou composicao controlada.

### Localizacao

Estado: sim funcional, real ainda nao iniciado.

- EKF sim existe em `dgbot_localization/config/sim/ekf.yaml`.
- SLAM Toolbox sim existe em `dgbot_localization/config/sim/slam_params.yaml`.
- Localizacao real depende de odometria real, IMU real e TF final dos sensores.

### Navegacao

Estado: pausada em simulacao.

- Planner e controller foram atualizados para plugins corretos do Jazzy.
- `collision_monitor` foi parametrizado.
- Bloqueador atual esta no `bt_navigator`.
- Nav2 real ainda nao deve avancar antes da tracao real e safety.

### Hardware Industrial

Estado: estrutura inicial, integracao real ainda nao iniciada.

- `dgbot_hardware` contem uma interface `ros2_control` mock/fake.
- Ainda nao ha driver Modbus TCP implementado.
- Ainda nao ha comunicacao com CLP Delta AS228T via codigo ROS 2.
- Ainda nao ha escrita/leitura real de registradores CANopen/CiA 402.

Proximo foco recomendado:

```text
driver de leitura Modbus, sem comando de movimento
```

### Safety

Estado: prototipo inicial.

- Existe watchdog C++ publicando `/emergency_stop`.
- Ainda falta integracao industrial com CLP, E-stop fisico, watchdog de
  registradores e regras de fail-safe.

## Principais Bloqueadores

1. Nav2 simulado ainda bloqueado no `bt_navigator`.
2. TF final da RealSense bloqueada por alteracoes mecanicas do robo.
3. Modbus/CANopen ainda sem driver de leitura/escrita.
4. Tracao real ainda nao validada.
5. Safety industrial ainda nao integrado com hardware real.

## Inconsistencias Encontradas

- O roteiro da Sprint 0 lista `dgbot_cloud`, mas a leitura atual de `src/` nao
  encontrou esse pacote no workspace.
- A Sprint 7 estava mais avancada do que o indice geral indicava.
- A Sprint 4 ja tem parte da estrutura aplicada, embora ainda nao tenha
  `real.launch.py` e `hybrid.launch.py` completos.
- A Sprint 10 possui um watchdog inicial, mas ainda nao existe safety
  industrial conectado ao CLP/hardware real.

## Proxima Sequencia Recomendada

1. Registrar e commitar o estado atual de sensores reais.
2. Iniciar Sprint 5 com leitura Modbus segura, sem movimento.
3. Criar documento tecnico de registradores AS228T/Modbus/CANopen.
4. Implementar primeiro no `dgbot_hardware` um monitor somente leitura.
5. Validar heartbeat/status/erros dos eixos.
6. So depois avancar para escrita de watchdog/enable.
7. Retomar Nav2 simulado em paralelo quando houver janela, corrigindo o
   `bt_navigator`.

## Observacao

Este percentual e uma estimativa tecnica de engenharia, nao uma metrica formal
de gerenciamento. Ele serve para orientar prioridade e risco.
