# Mapas aprovados

`factory_floor/sim-v001` foi aprovado na Sprint 8 **somente para simulação**.
É um mapa parcial da fábrica, resolução `0,05 m`, grade `274 × 238`, origem
`[-1,704; -3,960; 0]` no frame `map`. A origem não é pose global do AMR físico.
Aceite e limites: [relatório da Sprint 8](../docs/validation/sprint8-report.md).

Com o SLAM encerrado, a partir da raiz do workspace e overlay carregado:

```bash
ros2 launch dgbot_localization saved_map.launch.py \
  map:="$PWD/maps/factory_floor/sim-v001/map.yaml"
```

O map server publica somente o raster; não localiza nem comanda movimento.
O bundle inclui configs e manifesto com hashes do raster, arquivos comprimidos
e conteúdo original do grafo. `map.posegraph.gz` e `map.data.gz` preservam
integralmente a serialização e reduzem o tamanho no Git. Para futura restauração,
copiar o bundle para um diretório de trabalho e executar `gzip -dk map.posegraph.gz
map.data.gz` nele. A restauração/continuação do grafo ainda não foi validada;
não confundir essa possibilidade com o reload do raster já testado.

Mapas exploratórios ficam em `artifacts/maps/<versao>/`, ignorados pelo Git;
os gates guardam seus bundles em `log/validation/`. Não salvar no package
share instalado nem promover automaticamente um resultado de SLAM.

Após o gate de [mapeamento](../docs/validation/mapping.md), copiar para
`maps/<ambiente>/<versao>/` o bundle completo: YAML, PGM, posegraph, data,
configs e manifesto; grafo/data podem ser comprimidos sem perdas com hashes
dos arquivos comprimidos e descomprimidos. Revisar ambiente, origem,
resolução, hashes e relatório de aceite
antes de versionar. Um mapa simulado nunca é mapa aprovado para o AMR físico.
