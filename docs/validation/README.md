# Validação

Este diretório guarda procedimentos e evidências que sustentam uma decisão de
prontidão. Build verde, observação no RViz e teste funcional são níveis
diferentes e devem ser nomeados corretamente.

## Evidência Mínima

- data, branch e commit;
- perfil (`sim`, `real_sensors` ou cenário híbrido descrito);
- versões relevantes e hardware conectado;
- comando exato e parâmetros;
- resultado esperado, tolerância definida antes do ensaio e resultado medido;
- artefatos necessários e limitações conhecidas;
- conclusão: aprovado, reprovado ou inconclusivo.

Bags e logs grandes ficam em `artifacts/` ou armazenamento externo. O Markdown
versionado deve registrar caminho/hash e síntese suficiente para reproduzir.

## Procedimentos e Evidências

- [Validação visual em bancada dos sensores reais](real_sensors_bench_visual.md):
  LiDAR OLEI, RealSense RGB/depth e point cloud.
- [Validação Mecanum em simulação](mecanum_motion_validator_2026-07-09.md):
  evidência histórica de resposta; repetição atualmente bloqueada por disputa
  de `/cmd_vel` no único perfil simulado.
- [Snapshot TF em Graphviz](frames_2026-04-24_09.29.29.gv) e
  [PDF renderizado](frames_2026-04-24_09.29.29.pdf): evidência histórica de
  2026-04-24; não representa automaticamente a árvore atual.

## Gate Comum

Uma camada só avança quando o procedimento pode ser repetido por outra pessoa,
o critério é quantitativo quando possível, as falhas são visíveis e a
documentação/status foram atualizados. Hardware real exige ainda condição de
parada independente do software e rollback comprovado.
