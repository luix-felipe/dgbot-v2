# Relatório da Sprint 9 — 18 de setembro de 2026

## Estado

Concluída para simulação. Os quatro casos de aceite foram aprovados: três
ensaios Gazebo e um ensaio DDS com fontes sintéticas. Este último passou na
reexecução após corrigir a sincronização de descoberta do próprio teste.
Baseline Git: `bcfbbc7` (Sprint 8); mudanças desta sprint ainda não commitadas.
Nenhum hardware físico acionado. Não houve validação visual de GUI; o aceite
headless inspeciona scan, costmap, footprint, pose e ground truth por métricas.

## Entregas

- Novo pacote dgbot_navigation, C++17 e launchs Python.
- AMCL Omni e map server sobre factory_floor/sim-v001.
- NavFn A*, DWB holonômico, footprint comum e costmaps com scan mascarado.
- Behavior Tree própria com replanning, limpeza de costmap e recoveries.
- Smoother, collision monitor e gate exclusivo de simulação.
- Cliente de missão A -> B -> A e configuração versionada.
- RViz de navegação, testes leves e gate dinâmico isolado opt-in.

## Histórico de verificações

- Build inicial: aprovada; seis testes leves aprovados.
- A primeira proposta de B=(-1,5;1,5) não tinha clearance no mapa parcial;
  o teste rejeitou. B=(-0,5;1,5) pertence ao espaço livre conhecido validado.
- Sandbox bloqueou sockets DDS; esse ensaio não é aceite de navegação.
- AMCL produziu variância yaw -1,33e-15 por arredondamento. Gate aceita
  apenas tolerância numérica -1e-10 perto de zero, sem ampliar tolerâncias
  de pose/movimento. Variâncias significativamente negativas continuam inválidas.
- Primeiro gate após essa correção mostrou corrida de partida: readiness
  antes de todos os lifecycle ACTIVE. Gate passou a consultar os nove
  servidores; missão só começa após prontidão completa.
- Instalação local ainda correspondia à Sprint 7: máscara YAML da Sprint 8
  ausente. ROS launch apenas avisava e o filtro passava scan bruto; collision
  monitor corretamente bloqueava retornos próprios. Build completa atualiza
  recursos/observador. Preflight passa a recusar arquivos de configuração
  ausentes, sem iniciar com defaults silenciosos.
- Obstáculo lateral criado corretamente não aparecia no scan. Aumentar altura
  não resolveu; reposicionar à frente do sensor produziu retornos reais a
  aproximadamente 0,22 m. Isso é compatível com auto-oclusão do modelo, não
  demonstra cobertura lateral. Nenhuma geometria, máscara ou física foi alterada.
- Rodada `sprint9_final_20260918`: três casos Gazebo aprovados; quarto falhou
  antes do ensaio por ausência da primeira mensagem no prazo arbitrário de
  1 s. O teste agora aguarda descoberta/primeira saída com prazo finito de
  10 s. Reexecução selecionada: `1 passed in 10.23s`. Código de produção e
  tolerâncias de watchdog/parada permaneceram idênticos.

## Métricas de aceite

Máximos sobre as três metas de cada missão:

| Carga centrada | Erro XY map (m) | Erro yaw map (rad) | Erro XY world (m) | Erro yaw world (rad) |
|---|---:|---:|---:|---:|
| 0 kg | 0,07556 | 0,08336 | 0,09508 | 0,09310 |
| 20 kg | 0,04448 | 0,08853 | 0,05644 | 0,08905 |

Ambas completaram A -> B -> A, observaram comandos laterais e terminaram
paradas, com uma autoridade por `map -> odom` e `odom -> base_footprint`.
Nove servidores lifecycle ACTIVE e único produtor de `/cmd_vel/safe`.

- Cancelamento: action CANCELED, comando zero e chassi parado.
- Perda de scan em movimento: parada em `0,316 s` simulados; limite `0,65 s`.
- Caixa Gazebo `0,15 x 0,15 x 1,0 m`, colocada em coordenadas corporais
  `(0,55; 0,10)`, sem intersectar o footprint: scan real, marcação lethal no
  costmap e parada com deriva <= `0,03 m` durante `3 s` simulados.
- Timeout de meta: cliente retorna código 1, cancela e desabilita o gate.
- Fontes sintéticas DDS: frame errado, NaN, excesso de velocidade e timestamps
  passados/futuros rejeitados; lifecycle inativo bloqueia a saída.
- Intenção vencida: zero em `0,28 s` simulados; limite `0,35 s`.
- Relógio congelado e serviço de desabilitação: saída zero; reativar sem
  intenção nova não recupera o comando antigo.

## Build, testes e reprodução

Build limpa com diretórios novos em `/tmp/dgbot-sprint9-clean-r2ug1v`:
cinco pacotes aprovados em aproximadamente 1 min 54 s, durante a simulação.
Build normal/overlay também aprovada. Suíte padrão:
`144 testes, 0 erros, 0 falhas, 0 skips` — inclui wrappers CTest.
Os quatro casos dinâmicos são separados dessa contagem. Onze casos leves
do pacote novo aprovados; launchs carregam com `--show-args`.

Comandos de aceite efetivamente executados, com os setups carregados:

```bash
DGBOT_VALIDATION_DIR="$PWD/log/validation/sprint9_final_20260918" \
  PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -p no:cacheprovider -q -s -x \
  src/autonomy/navigation/validation/test_navigation_runtime.py
# Após sincronizar a descoberta DDS no último caso:
DGBOT_VALIDATION_DIR="$PWD/log/validation/sprint9_final_gate_discovery" \
  PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -p no:cacheprovider -q -s -x \
  src/autonomy/navigation/validation/test_navigation_runtime.py -k invalid_intentions
```

Para repetir todos com o teste corrigido, seguir [navigation.md](navigation.md).
Domínios DDS e partições Gazebo próprios; nenhum processo alheio encerrado.
Gazebo `8.15.0`, Nav2 `1.3.13`, robot_localization `3.8.3`,
ros_gz_sim `1.0.24`. Versões Debian/hashes: [manifesto](sprint9/manifest.json).

Evidências preservadas para versionamento:
[missão 0 kg](sprint9/aba-0kg-summary.json),
[missão 20 kg](sprint9/aba-20kg-summary.json),
[falhas/obstáculo Gazebo](sprint9/faults-summary.json),
[gate DDS](sprint9/gate-summary.json),
[TF 0 kg](sprint9/aba-0kg-tf.log), [TF 20 kg](sprint9/aba-20kg-tf.log),
[build limpa](sprint9/clean-build.log), [resultado colcon](sprint9/colcon-result.log).
Poses efetivas: [obstáculo](sprint9/obstacle-pose.log),
[LiDAR](sprint9/lidar-pose.log). Logs completos ficam nos diretórios de ensaio
em `log/validation/`, ignorados pelo Git; caminhos locais não são requisitos
para usar o pacote. Nenhum commit/push realizado nesta entrega.

Critérios: [navigation.md](navigation.md).
Arquitetura: [navigation.md](../architecture/navigation.md).
Safety/mux/E-stop da Sprint 10 e validação física permanecem pendentes.
Este aceite não certifica cobertura de proteção 360 graus, morte abrupta do
cliente de missão, exploração da fábrica inteira ou operação do AMR físico.

## Adendo — regressão após a Sprint 10

Em 21 de outubro de 2026, o gate integral foi repetido com a cadeia final
`sim_command_gate -> cmd_vel/nav -> command_safety -> cmd_vel/safe`. Os quatro
casos passaram em `355,23 s`: A -> B -> A com 0 kg e 20 kg, falhas/obstáculo e
entradas sintéticas inválidas/watchdog. `command_safety` foi o único publisher
de `/cmd_vel/safe`; ambas as missões terminaram paradas e com TF único.

Esse adendo substitui somente a pendência de regressão da camada lógica. Safety
físico e validação no AMR real continuam pendentes. Evidências atuais:
[relatório da Sprint 10](sprint10-report.md).
