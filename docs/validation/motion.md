# Validação de Movimento Mecanum e Odometria

## Escopo e segurança

Este documento fecha a Sprint 5 somente para os backends de software `mock` e
`sim`. O procedimento não autoriza torque nem movimento no AMR físico. O
arquivo de parâmetros inicia em modo monitor (`run_validation: false`); apenas
`validate_motion.launch.py` habilita a sequência automática e a direciona para
`cmd_vel/test`, que atravessa `dgbot_safety` antes de chegar a
`cmd_vel/safe`.

## Cadeia validada

```text
motion_validator (C++) -> cmd_vel/test -> command_safety
                       -> cmd_vel/safe -> mecanum_drive_controller
                        -> quatro wheel joints -> mock | Gazebo
                        -> joint_states + odom/raw + odom -> base_footprint
```

No perfil `sim`, o plugin oficial `OdometryPublisher` observa a pose real do
modelo no mundo e publica apenas `/model/dgbot/ground_truth`. Um bridge
unidirecional cria `/ground_truth/odom`; o TF de ground truth não é bridged.
Assim, `mecanum_drive_controller` continua sendo a única autoridade de
`odom -> base_footprint`.

O modelo neutro usa colisões cilíndricas econômicas. O launch do Gazebo ativa
`mecanum_contact:=true`, que substitui cada colisão por uma esfera com raio
`0,0475 m`, `mu=1`, `mu2=0` e direção de tração diagonal expressa no chassi.
O modelo de contato segue o exemplo oficial do Gazebo Sim 8; os nove roletes
permanecem detalhados no visual. Cada roda preserva os `0,400 kg` provisórios.

## Perfil e tolerâncias de aceite

Os limites abaixo foram declarados antes do ensaio final e estão versionados
em `config/motion_validation.yaml`.

| Métrica | Perfil | Limite |
|---|---:|---:|
| velocidade linear | `0,10 m/s` por `1,0 s` | erro primário `<= 0,03 m` |
| velocidade angular | `0,25 rad/s` por `1,0 s` | erro primário `<= 0,08 rad` |
| translação fora do eixo | — | `<= 0,04 m` |
| rotação fora do eixo | — | `<= 0,08 rad` |
| odometria contra ground truth | — | posição `<= 0,04 m`; yaw `<= 0,08 rad` |
| parada após comando zero | — | `<= 0,50 s` |
| repetibilidade, duas execuções | — | translação `<= 0,02 m`; rotação `<= 0,04 rad` |

Cada caso também exige os sinais esperados das quatro juntas:

| Caso | FL | FR | RL | RR |
|---|---:|---:|---:|---:|
| frente / trás | `+ / -` | `+ / -` | `+ / -` | `+ / -` |
| esquerda / direita | `- / +` | `+ / -` | `+ / -` | `- / +` |
| anti-horário / horário | `- / +` | `+ / -` | `- / +` | `+ / -` |

## Como executar

Depois de `build`, valide primeiro o contrato sem física:

```bash
ros2 launch dgbot_hardware validate_motion.launch.py backend:=mock
```

Depois valide o contato no Gazebo Harmonic, por padrão headless:

```bash
ros2 launch dgbot_hardware validate_motion.launch.py backend:=sim
```

Para acompanhar visualmente:

```bash
ros2 launch dgbot_hardware validate_motion.launch.py \
  backend:=sim gui:=true headless:=false
```

O processo termina sozinho. `VALIDATION PASS` e código de saída zero aprovam o
gate; qualquer critério reprovado produz `VALIDATION FAIL` e código diferente
de zero. Não execute os dois backends ao mesmo tempo.

## Evidências de 19 de agosto de 2026

Ambiente: ROS 2 Jazzy, Gazebo Sim `8.11.0` / Harmonic, mundo mínimo com passo
de `0,001 s`, controlador a `100 Hz` e validador a `20 Hz`.

O mock aprovou os 12 casos com deslocamentos ideais de `0,1000 m` ou
`0,2500 rad`, erro de odometria zero e parada em `0,050 s`.

O ensaio final do Gazebo também aprovou os 12 casos:

| Caso | Repetição 1 | Repetição 2 | Maior erro primário |
|---|---:|---:|---:|
| frente | `0,1021 m` | `0,1016 m` | `0,0021 m` |
| trás | `-0,1075 m` | `-0,1026 m` | `0,0075 m` |
| esquerda | `0,0944 m` | `0,0882 m` | `0,0118 m` |
| direita | `-0,0931 m` | `-0,0932 m` | `0,0069 m` |
| anti-horário | `0,2429 rad` | `0,2539 rad` | `0,0071 rad` |
| horário | `-0,2442 rad` | `-0,2407 rad` | `0,0093 rad` |

Piores valores agregados: acoplamento translacional `0,0101 m`, acoplamento
angular `0,0005 rad`, erro de posição da odometria `0,0122 m`, erro de yaw
`0,0068 rad`, parada `0,050 s`, dispersão linear `0,0062 m` e dispersão
angular `0,0110 rad`.

Durante o desenvolvimento, o primeiro ensaio expôs que os roletes eram apenas
visuais: não havia deslocamento lateral. Essa falha não foi mascarada por
tolerâncias; o perfil físico de roletes passivos foi implementado e o ensaio
completo foi repetido. Uma execução posterior com dois servidores Gazebo foi
descartada por dupla publicação de `/clock` e não integra estas evidências.

## Ressalva de revalidação — 17 de setembro de 2026

As evidências históricas acima cobrem seis direções no mundo mínimo; não
certificam as diagonais no chão de fábrica nem a parada física do chassi.
Na Sprint 7, o validador passou a iniciar comando e medição juntos e a
consultar também a velocidade de ground truth na condição de parada.
O perfil opcional `include_diagonals:=true` acrescenta duas diagonais.

O gate ampliado de fábrica reprovou limites de deslocamento, parada e
repetibilidade nas diagonais. A aprovação histórica da Sprint 5 não deve
ser extrapolada para esse perfil. Preservar as tolerâncias e investigar
contato dos roletes e frenagem antes de liberar trajetórias automáticas.
O contato reduzido de atrito direcional substituiu a implementação de
36 roletes passivos; as reprovações acima descrevem a implementação anterior.
Após essa correção e a entrada de predição do EKF, dois gates completos
aprovaram as oito direções, duas repetições por direção, com `0 kg` e `20 kg`
adicionais simulados. Parada após zero até `0,150 s`, sem relaxar os limites.
Evidências finais: [relatório da Sprint 7](sprint7-report.md).
Consultar [o gate da localização](localization.md).

## Gates adicionais de consolidação

O gate básico mantém seus seis movimentos e limites originais. Para incluir
duas diagonais e três movimentos com translação e rotação simultâneas:

```bash
ros2 launch dgbot_hardware validate_motion.launch.py backend:=mock \
  include_diagonals:=true include_combined:=true
ros2 launch dgbot_hardware validate_motion.launch.py backend:=sim \
  gui:=false headless:=true include_diagonals:=true include_combined:=true
```

São 11 casos, duas repetições por caso. O validador C++ usa a solução analítica
SE(2) do twist constante no corpo, não uma reta no frame mundial. Confere erro
vetorial do ponto final, yaw, sinais das rodas derivados da geometria do
controlador, repetibilidade translacional/angular e parada. A geometria é
lida pelo launch de `controllers.yaml`; não foi criado outro controlador.

`test_geometry_contract.py` expande o URDF e cruza nomes, raio e meia geometria
média das rodas com o YAML do controlador. Também verifica se os dois
footprints cobrem a projeção conservadora das colisões simuladas no frame
corporal, sem usar malhas visuais para definir colisão. Casos negativos
alteram raio, posição, nome de junta e tamanho do footprint para demonstrar
que divergências são recusadas. A tolerância geométrica de 0,5 micrômetro
preserva o arredondamento documentado do CAD; não é precisão física medida.

O gate opt-in `DGBOT_ENABLE_MECANUM_TESTS` executa GenericSystem, controlador
oficial e safety. Exercita twists combinados, reversão de comando, odometria,
perda de fonte e saturação. Para provocar saturação sem aumentar os limites
de safety, uma fixture **temporária e exclusivamente mock** reduz as interfaces
de rodas para 2 rad/s. O ensaio distingue o twist solicitado daquele resultante
das velocidades limitadas: limitar rodas individualmente pode mudar a direção
do movimento. Não presumir preservação de proporções nem aprovar essa política
para hardware físico. Os arquivos de controle de produção não são alterados.

Reprodução e CI: [convenções de desenvolvimento](../development/conventions.md#ci-e-regressão-reproduzível).

### Verificação local — 26/10/2026

Build limpo dos sete pacotes aprovado, seguido por rebuild incremental e
repetição dos gates. Resultados da versão consolidada:

| Gate | Resultado |
|---|---|
| Contratos estáticos e testes C++ | 208 casos, sem erros/falhas/skips |
| Mecanum combinado, saturação e validador automático mock | 3 casos aprovados; o validador contém 22 medições |
| Safety DDS e parada das rodas mock | 4 + 1 casos aprovados |
| Modbus TCP somente loopback | 16 casos aprovados |
| Bringup sem Gazebo | 5 casos aprovados |
| Validador ampliado Gazebo Harmonic 8.15.0 | 22/22 medições aprovadas, mundo mínimo e carga adicional de 0 kg |

A contagem de 208 considera os casos JUnit/GTest, sem recontar wrappers do
CTest. As 22 medições do validador não são somadas novamente aos três casos
pytest que o exercitam. Os relatórios anteriores permanecem históricos, com
o método de contagem registrado à época.

Nas seis medições combinadas Gazebo, o maior erro vetorial observado foi
0,0056 m e o maior erro angular foi 0,0125 rad; parada até 0,100 s. São
resultados de simulação desse ensaio, não especificações do AMR físico.
Nenhum limite de aceite, parâmetro físico ou controlador foi alterado para
aprovar os novos casos.

A automação expôs corridas na preparação dos testes antigos: relógio simulado
enviado antes da descoberta, retomada observada só depois de cessar comandos
e publisher industrial considerado visível apenas pelo próprio cache local.
Os testes agora aguardam os eventos relevantes, incluindo visibilidade em
participante DDS independente no último caso, sem mudar o preflight ou os
watchdogs de produção e sem adicionar tentativas automáticas de aprovação.

Logs, XML/JSON, revisão, hashes e versões estão no diretório temporário local
`/tmp/dgbot-consolidation.WV3XzC`, que pode ser removido pelo sistema. Versões
observadas: controller manager 4.48.1, controlador Mecanum 4.42.1,
`gz_ros2_control` 1.2.20 e libmodbus 3.1.10.

A regressão integral SLAM/Nav2 e o gate com 20 kg não foram repetidos nesta
consolidação. O workflow remoto não foi publicado/executado. A imagem oficial
fixada foi baixada e seu digest confirmado, mas o bootstrap do container local
parou em HTTP 403 no repositório ROS; a consulta HTTPS também não validou o
certificado. Não foram desativadas verificações de assinatura/TLS. Portanto,
os resultados locais não aprovam o bootstrap nem a execução remota da CI.

## Covariâncias iniciais

`odom/raw` usa diagonais explícitas em `[x, y, z, roll, pitch, yaw]`:

```text
pose:  [0.01, 0.04, 1e6, 1e6, 1e6, 0.04]
twist: [0.02, 0.08, 1e6, 1e6, 1e6, 0.08]
```

São variâncias iniciais conservadoras para odometria planar somente de rodas:
lateral e yaw recebem menor confiança que o eixo longitudinal; Z, roll e pitch
não são observados. Esses números servem ao software simulado e deverão ser
substituídos por covariâncias medidas antes da fusão física no EKF.

## Pendências para o robô físico

- medir raio efetivo sob carga, wheelbase e bitola;
- confirmar montagem e quiralidade das quatro rodas;
- medir resolução, escala, sinal e latência dos encoders;
- repetir os ensaios com área isolada, E-stop validado e rodas inicialmente
  suspensas, conforme os gates de hardware;
- estimar covariâncias a partir de dados repetidos do AMR real.
