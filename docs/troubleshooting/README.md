# Troubleshooting

Use este domínio para diagnósticos reproduzíveis. O objetivo não é apenas
encontrar um ajuste que funcione, mas separar causa de ambiente, transporte,
contrato ROS, TF, configuração e algoritmo.

## Ordem de Investigação

1. confirme diretório, branch, overlay e dependências;
2. confirme processo e nó;
3. confirme tipo, produtores, consumidores e QoS do tópico;
4. meça frequência, timestamp e `frame_id`;
5. confirme tempo e árvore TF;
6. confira parâmetro, lifecycle e logs;
7. somente então altere algoritmo ou configuração.

Baseline rápido:

```bash
./tools/ws.bash doctor
ros2 doctor --report
ros2 node list
ros2 topic list -t
ros2 topic info --verbose /scan
ros2 topic info --verbose /cmd_vel
```

A [referência de terminal](../development/terminal_reference.md) traz comandos
por subsistema e marca os que exigem simulação, hardware ou `sudo`.

## Como Registrar um Caso

Cada arquivo deve conter:

- sintoma observável e impacto;
- ambiente, perfil, commit e comando que reproduz;
- hipóteses testadas, inclusive as descartadas;
- evidências relevantes, sem segredos ou dumps desnecessários;
- causa raiz ou estado `pendente`;
- correção, regressão e como reverter.

Não chame uma hipótese de causa raiz sem um teste que diferencie as duas.

## Casos Registrados

- [LiDAR em `range_min` com Ogre2](lidar_range_min_ogre2.md)
- [Nav2 Jazzy: `bt_navigator` e `docking_server`](nav2_jazzy_bt_docking.md)
- [Nav2: parede invisível nos costmaps](nav2_invisible_wall_pending.md)
