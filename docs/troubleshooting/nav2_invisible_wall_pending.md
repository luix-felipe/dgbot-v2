# Nav2 — Parede Invisivel nos Costmaps

## Status

Observado. Ainda nao diagnosticado.

Registro criado em 2026-06-23.

## Contexto

Durante a validacao inicial da Sprint 3, o DGBOT conseguiu:

- subir SLAM e Nav2;
- salvar um primeiro mapa `factory_floor`;
- habilitar pelo menos o `global_costmap`;
- iniciar testes de navegacao no RViz.

Foi observada uma possivel "parede invisivel" durante a navegacao/costmap,
junto com pequenas inversoes ou respostas inconsistentes de movimento.

## Sintoma

O robo parece interpretar uma area livre como obstaculo ou limita a navegacao
como se existisse uma barreira nao visivel no mundo.

O sintoma ainda nao foi localizado com precisao em:

- `Map`;
- `Global Costmap`;
- `Local Costmap`;
- `LaserScan`;
- `footprint`;
- TF;
- odometria;
- controle das rodas.

## Hipoteses Abertas

- Ruido ou artefato no mapa salvo.
- `obstacle_layer` marcando obstaculos antigos.
- `inflation_layer` grande demais para o ambiente.
- Footprint maior ou deslocado.
- LiDAR enxergando parte do proprio robo.
- TF entre `base_footprint` e `laser_frame` desalinhada.
- Odometria/cinematica mecanum causando deslocamento incorreto.
- Controle das rodas com sinais ou orientacoes ainda nao suficientemente
  validados.

## Decisao Atual

Antes de investigar profundamente a parede invisivel, a prioridade passa a ser
validar um controle mais preciso das rodas.

Motivo:

- se o robo nao responder corretamente a comandos basicos de roda/cinematica,
  o Nav2 pode parecer errado mesmo quando planner, costmaps e SLAM estao
  funcionando;
- inversoes pequenas podem contaminar a odometria e fazer o costmap parecer
  deslocado;
- um script de teste de rodas ajuda a separar problema de navegacao de problema
  de controle baixo nivel.

## Proxima Acao Recomendada

Criar ou validar um script/procedimento de controle das rodas para testar:

- frente;
- tras;
- lateral esquerda;
- lateral direita;
- rotacao horario/anti-horario;
- diagonais mecanum;
- velocidades baixas e simetricas;
- sinal de cada roda;
- resposta da odometria para cada comando.

## Comandos Uteis Para Retomar Depois

Conferir comandos emitidos pelo Nav2:

```bash
timeout 10 ros2 topic echo /cmd_vel_nav
timeout 10 ros2 topic echo /cmd_vel
```

Conferir mapa/costmaps:

```bash
timeout 5 ros2 topic echo /global_costmap/costmap --once
timeout 5 ros2 topic echo /local_costmap/costmap --once
```

Limpar costmaps sem alterar arquivos:

```bash
ros2 service call /global_costmap/clear_entirely_global_costmap nav2_msgs/srv/ClearEntireCostmap {}
ros2 service call /local_costmap/clear_entirely_local_costmap nav2_msgs/srv/ClearEntireCostmap {}
```

Conferir TF principal:

```bash
timeout 5 ros2 run tf2_ros tf2_echo map base_footprint
timeout 5 ros2 run tf2_ros tf2_echo base_footprint laser_frame
```

## Criterio Para Fechar Este Registro

Este registro so deve ser fechado quando for identificado se a parede invisivel
vem de:

- mapa;
- costmap;
- sensor;
- TF;
- footprint;
- odometria;
- controle das rodas.
