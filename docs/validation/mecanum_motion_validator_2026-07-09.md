# Validacao Mecanum em Simulacao - 2026-07-09

> **Evidência histórica; não execute o comando abaixo no perfil atual.** O
> `sim.launch.py` também inicia Nav2/collision monitor, criando produtores
> concorrentes em `/cmd_vel`. O ensaio só poderá ser repetido com segurança
> depois de existir um perfil simulado `base-only` ou uma opção que desative
> todos os demais produtores de velocidade.

## Contexto

Validacao da resposta mecanum do DGBOT em simulacao antes de avancar para a
camada industrial ROS 2 -> CLP/Modbus -> CANopen.

O teste usa o no `mecanum_motion_validator`, instalado pelo pacote
`dgbot_bringup`, para publicar comandos em `/cmd_vel` e medir o resultado em
`/odom`.

## Arquivo

- `src/dgbot_bringup/dgbot_bringup/mecanum_motion_validator.py`

## Comando

Comando registrado no ensaio de 2026-07-09, preservado para rastreabilidade:

```bash
ros2 run dgbot_bringup mecanum_motion_validator --ros-args -p linear_speed:=0.20 -p motion_duration:=4.0
```

Parametros usados:

- `linear_speed`: `0.20 m/s`
- `angular_speed`: `0.35 rad/s`
- `motion_duration`: `4.0 s`
- `pause_duration`: `1.0 s`

## Resultado Esperado

- Movimento linear esperado: `0.20 m/s * 4.0 s = 0.80 m`
- Rotacao esperada: `0.35 rad/s * 4.0 s = 1.40 rad`

## Resultado Medido

| Teste | Esperado | Medido | Erro |
| --- | ---: | ---: | ---: |
| `forward` | `+0.800 m` | `+0.776 m` | `-3.0%` |
| `backward` | `-0.800 m` | `-0.777 m` | `-2.8%` |
| `left` | `+0.800 m` | `+0.756 m` | `-5.5%` |
| `right` | `-0.800 m` | `-0.756 m` | `-5.5%` |
| `rotate_left` | `+1.400 rad` | `+1.340 rad` | `-4.3%` |
| `rotate_right` | `-1.400 rad` | `-1.323 rad` | `-5.5%` |

Acoplamentos observados:

- `forward`: `dy=-0.003 m`, `dyaw=0.000 rad`
- `backward`: `dy=+0.003 m`, `dyaw=0.000 rad`
- `left`: `dx=+0.003 m`, `dyaw=-0.000 rad`
- `right`: `dx=-0.003 m`, `dyaw=0.000 rad`
- rotacoes: `dx` e `dy` praticamente nulos

## Conclusao

A resposta mecanum em simulacao esta coerente:

- sentidos principais corretos;
- frente/traseira simetricas;
- esquerda/direita simetricas;
- rotacao esquerda/direita simetrica;
- baixo acoplamento entre eixos;
- erro de escala entre aproximadamente `-2.8%` e `-5.5%`, aceitavel para esta
  etapa em simulacao com fisica.

O resultado permite avancar a Sprint 4 para a etapa de interface de comandos e
preparacao da camada ROS 2 que futuramente traduzira comandos para CLP/Modbus.

Essa conclusão vale para o escopo histórico daquele ensaio. Ela não libera
hardware real nem substitui uma revalidação da branch atual.

## Observacoes

- O teste publica diretamente em `/cmd_vel`; nao rodar junto com teleop ou Nav2.
- O único `sim.launch.py` atual sobe Nav2; portanto o procedimento não é hoje
  reproduzível sem refatorar o perfil de execução.
- O nó calcula e registra erro, mas ainda não aplica tolerâncias, não retorna
  sucesso/falha como teste automatizado e precisa de encerramento manual.
- O validador ainda deve ser mantido como ferramenta de bancada/simulacao para
  comparar respostas antes e depois de ajustes no controlador, fisica ou
  integracao industrial.
- A suspeita de "parede invisivel" em costmaps permanece registrada em
  `docs/troubleshooting/nav2_invisible_wall_pending.md` e nao foi tratada neste
  teste.

## Proximos Passos

- Corrigir pequeno detalhe visual no log: adicionar espaco entre `m,` e
  `measured` quando o valor esperado e zero.
- Criar um perfil `base-only` e transformar limites/resultado em teste
  automatizado antes de usar o validador como gate de aceite.
- Usar os resultados como baseline antes de iniciar a camada de traducao
  ROS 2 -> Modbus.
