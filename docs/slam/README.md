# SLAM e Mapas

Este domínio cobre o SLAM Toolbox, geração de `/map`, salvamento e critérios de
qualidade. Mapeamento e localização em mapa pronto são modos diferentes e devem
ter launches/parâmetros explícitos.

## Estado Atual

O `sim.launch.py` inicia SLAM Toolbox em modo `mapping` com:

- `scan_topic: /scan`;
- frames `map`, `odom` e `base_footprint`;
- resolução de `0.05 m`;
- `use_sim_time: true`.

A configuração está em
`src/dgbot_localization/config/sim/slam_params.yaml`. O workspace ainda não
possui perfil real de SLAM nem fluxo operacional de localização em mapa salvo.
O bloco AMCL presente no YAML do Nav2 não é iniciado por esse fluxo de mapping.

## Verificação e Salvamento

```bash
ros2 node info /slam_toolbox
ros2 topic info --verbose /map
ros2 topic hz /map
ros2 topic echo /map_metadata --once --timeout 5

mkdir -p artifacts/maps
ros2 run nav2_map_server map_saver_cli \
  -f artifacts/maps/factory_floor_candidate
```

O destino `artifacts/` evita sobrescrever mapas versionados. A ferramenta
`nav2_map_server` é uma dependência externa e pode não estar instalada no host.

## Critérios Para Aceitar um Mapa

- escala e resolução conferidas contra uma distância física conhecida;
- paredes alinhadas, sem duplicação relevante após fechamento de loop;
- corredores e passagens compatíveis com footprint e margem de segurança;
- ausência de rastros do próprio robô ou obstáculos temporários dominantes;
- YAML/PGM abrem em uma execução limpa;
- ambiente, pose inicial, commit e parâmetros registrados.

Somente mapas revisados devem sair de `artifacts/` para um diretório
versionado. O próximo passo é separar claramente `mapping` de `localization`,
definir o mapa aprovado e validar relocalização no robô real.
