# Modelo DGBOT Derivado do CAD

## Estado

O modelo foi promovido à camada mecânica oficial em 18 de agosto de 2026.
`urdf/dgbot.urdf.xacro` compõe `urdf/model/mechanical.urdf.xacro` com os
frames de câmera e IMU; hardware e sensores usam esse wrapper canônico. Após
a validação integrada, o modelo anterior, suas malhas, os launches provisórios
e a exportação bruta foram removidos do workspace para evitar ambiguidades.

## Separação de responsabilidades

- O CAD fornece malhas e posições. Massas, centros de massa e inércias da
  exportação atual foram rejeitados após confirmação de material incorreto.
- `dgbot_description` converte esses dados para REP-103, TF e URDF semântico;
  essa descrição é agora o padrão do workspace.
- `dgbot_hardware` continua proprietário de `ros2_control` e backends.
- `dgbot_sensors` continua proprietário dos sensores simulados e bridges.

Nenhum launch, nome de junta, plugin ou configuração gerada automaticamente
pelo conversor CAD foi incorporado.

## Dados preservados

| Dado | Valor no modelo | Situação |
|---|---:|---|
| envelope do chassi | `0,60003 × 0,60002 × 0,43691 m` | extraído da malha |
| origem do `base_link` sobre o piso | `0,1644 m` | derivada do ponto inferior da roda |
| raio de colisão da roda | `0,0475 m` | extraído da malha; medir sob carga |
| wheelbase | `0,453 m` | extraído dos centros |
| bitola média | aproximadamente `0,5481 m` | pequena assimetria preservada |
| subtotal mecânico e LiDAR | `47,250 kg` | chassi, quatro rodas e LiDAR |
| eletrônica embarcada estimada | `3,000 kg` | computador, controle e eletrônica interna |
| massa sem carga | `50,250 kg` | subtotal mais eletrônica embarcada |
| massa com carga | `50,250 kg + payload_mass` | carga útil configurável em quilogramas |
| centro de massa provisório do chassi | `(0; 0; 0,081556) m` | centro da colisão simplificada |
| centro provisório do LiDAR | `(0,270; 0; -0,0105) m` em `base_link` | confirmar referência/scan plane |

O modelo aplica rotação de `+π/2` em Z às malhas. Isso converte o CAD, que
usa X lateral e Y longitudinal, para X frontal, Y esquerdo e Z superior.

## Proveniência das malhas

| Destino no modelo | SHA-256 da origem |
|---|---|
| `chassis.stl` | `e6c944f543c963b5a4a25805fabc65c75a9e55a10e859663d2f1396a36e76d2b` |
| `front_left_wheel.stl` | `fbf087037ce0e17f2fab9988d0cadc530b154c96fc3caf2d8709c19a886d3088` |
| `front_right_wheel.stl` | `34d0b7a1f208c81a9112e90e510cbb2c10eaa49b525d868a257190a4d768fc3e` |
| `rear_left_wheel.stl` | `224491d57c28564dbc0bd64d965fdc2dc5b38376d246a4cf5211110682d401c5` |
| `rear_right_wheel.stl` | `1b7cdd644d54f9ee328fb1371b45eb0e077d828b76c5b251e6b6f091dd8a858d` |
| `lidar.stl` | `2d8ba4331ea04abe14b6009f4f590ec7c8de0e18504a79bcab7f35094fdfa680` |
| `component_2.stl` | `f8abf5727f3f5f14d075781fe159847250f732252a9c135f813e7cb9b19e50b4` |
| `component_3.stl` | `47562f84ff3c9014e490b7c34d0e41532da4ff7da5ff7342a2717e0774c6eec5` |

## Decisões de modelagem

- O CADista confirmou que a exportação atribuiu material/estrutura incorretos,
  provavelmente tratando rodas e outras peças como alumínio maciço. Foram
  rejeitados tanto as massas quanto os tensores de inércia dessa exportação.
- Até a pesagem física, o modelo reutiliza o baseline histórico: `45,2 kg`
  no chassi, `0,4 kg` por roda e `0,45 kg` no LiDAR. Esses componentes somam
  `47,250 kg`.
- A eletrônica embarcada acrescenta uma estimativa explícita de `3,000 kg`,
  concentrada provisoriamente no interior do chassi. Assim, a massa do AMR sem
  carga é `50,250 kg`; a câmera ainda não está incluída.
- A carga útil é opcional e configurada pelo argumento `payload_mass`, em
  quilogramas. Para simulação, ela é representada por uma caixa centralizada de
  `0,400 × 0,400 × 0,200 m` apoiada sobre a tampa. Sua massa e sua inércia são
  adicionadas à dinâmica somente quando o valor informado é positivo.
- As inércias provisórias são calculadas a partir das colisões simplificadas:
  caixa para chassi/LiDAR e cilindro para cada roda.
- Frames das rodas ficam nos centros geométricos, não na face interna do eixo.
- As quatro malhas de roda recebidas são cilindros facetados e permanecem
  preservadas somente como fonte. O visual do modelo usa cubo, flanges e nove
  roletes paramétricos por roda.
- A quiralidade visual usa o arranjo Mecanum em X: os pares diagonais têm a
  mesma inclinação e os pares do mesmo eixo são espelhados.
- Quantidade e medidas dos roletes são provisórias e centralizadas em
  `properties.xacro` para ajuste após inspeção do componente físico.
- Quatro motorredutores visuais acompanham o eixo de cada roda e apontam para o
  centro do chassi. Dimensões e carcaças aguardam desenho ou medição do motor.
- A abertura superior medida na malha é de aproximadamente `0,480 × 0,480 m`.
  Uma tampa provisória de `0,540 × 0,540 × 0,003 m` cobre a abertura com
  `0,030 m` de apoio por lado e quatro fixadores sobre os perfis.
- Motores e tampa não acrescentam massa ou colisões próprias: o CAD não informa
  suas propriedades, e o envelope de colisão do chassi já engloba ambos. A
  estimativa de `3,000 kg` representa o conjunto de eletrônica, sem alterar
  essa decisão sobre as peças mecânicas.
- Chassi, LiDAR e peças fixas usam STL detalhado; as rodas usam primitivas
  paramétricas. Todas as colisões continuam sendo caixas ou cilindros simples.
- Peças 2 e 3 permanecem separadas e com nomes provisórios.
- Peças sem massa confirmada não recebem inércia para evitar inventar ou
  duplicar a massa provisória do chassi.
- `laser_frame` existe, mas sua orientação permanece provisória.
- Câmera e IMU não aparecem na exportação recebida. Seus frames históricos são
  acrescentados somente pelo wrapper oficial, mantendo essa origem explícita.

## Gates restantes após a promoção para simulação

O visual, os eixos, o repouso no Gazebo e os overlays mock/sim foram validados.
Antes do hardware real ainda é obrigatório:

1. confirmar frente física, revisão e unidade do CAD;
2. identificar as peças 2 e 3;
3. pesar o AMR completo sem carga e registrar, idealmente, a carga em cada
   roda;
4. medir raio efetivo, wheelbase, bitola e vão livre;
5. confirmar centro, plano de medição e orientação do LiDAR;
6. confirmar massa máxima, dimensões, posição e fixação da carga útil real;
7. confirmar as montagens físicas de câmera e IMU.

As oito malhas de origem necessárias permanecem em `meshes/model/`, com hashes
registrados acima. Os arquivos auxiliares do conversor CAD não fazem parte da
arquitetura ROS 2 e foram descartados após a promoção.

## Validações executadas

Em 18 de agosto de 2026, o modelo passou pelas seguintes verificações:

- expansão Xacro, validação `check_urdf` e conversão URDF para SDF;
- árvore sem carga de dezesseis links, com `base_footprint` como raiz;
- publicação das quatro juntas e de toda a árvore TF;
- transformação `base_footprint -> laser_frame` em
  `(0,270; 0; 0,154) m`, sem rotação;
- preservação das oito malhas de origem e resolução das quatro usadas no URDF;
- colisões primitivas, massa provisória e matrizes de inércia positivas;
- massa total de `50,250 kg` sem carga e de `70,250 kg` no ensaio com
  `payload_mass:=20.0`;
- repouso no Gazebo Harmonic com duas leituras de pose em
  `z = -0,000001 m` e RPY nulo;
- repouso do modelo com `20,000 kg` de carga no Gazebo Harmonic em
  `z = -0,000001 m` e RPY nulo;
- suíte completa antes da promoção: 60 testes, sem erros, falhas ou testes
  pulados.

Em 19 de agosto de 2026, a Sprint 5 acrescentou um perfil de contato exclusivo
do Gazebo com nove roletes passivos por roda. Esse perfil histórico aprovou
os 12 ensaios originais, mas foi substituído em 17/09/2026 por contato de
raio constante/atrito direcional após reprovar diagonais e parada na fábrica.
A massa e o visual permanecem preservados; não existem mais 36 juntas
passivas. Resultados e limites: [`motion.md`](motion.md).

Para repetir a inspeção visual e o ensaio físico do modelo oficial:

```bash
ros2 launch dgbot_description view_model.launch.py
ros2 launch dgbot_description simulation.launch.py
```

Para inspecionar e simular, por exemplo, uma carga útil de `20 kg`:

```bash
ros2 launch dgbot_description view_model.launch.py \
  xacro_args:="payload_mass:=20.0"
ros2 launch dgbot_sensors factory_sim.launch.py payload_mass:=20.0
```

O valor é massa, não capacidade nominal: `payload_mass` permite estudar o
efeito da carga, mas não declara que o chassi ou os motores suportam aquele
valor. A capacidade máxima só poderá ser definida depois da validação mecânica.

Os resultados automatizados fecharam o gate estrutural e a estabilidade
inicial do item 7. Em seguida, a integração oficial descrita em
`model-sensors.md` fechou o acoplamento dos overlays de controle e sensores.
As medições físicas continuam pendentes; a validação quantitativa de movimento
foi concluída apenas para os backends `mock` e Gazebo.
