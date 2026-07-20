# Roadmap Vivo da Refatoração

Atualizado em 2026-07-18 para a branch `refactor/architecture-v2`.

Este roadmap descreve o que ainda será construído e os gates técnicos entre
simulação, bancada e AMR real. Os arquivos em `docs/sprints/` permanecem como
histórico de planejamento; o estado executável atual está em
[status.md](status.md).

## Direção

A evolução segue `SITL -> bancada/HIL -> hardware real`. Cada camada deve
manter o mesmo contrato ROS 2 sempre que possível, mudando a fonte física dos
dados sem misturar configurações de `sim`, `real` e `hybrid`.

Princípios que bloqueiam avanço prematuro:

- uma única autoridade por transformação TF;
- uma única saída de comando depois do safety;
- fonte de tempo e de odometria explícita por perfil;
- leitura e validação antes de qualquer escrita em hardware industrial;
- evidência reproduzível para liberar a fase seguinte.

## Fases

| Fase | Resultado esperado | Estado |
| --- | --- | --- |
| 0. Baseline do workspace | Oito pacotes compilam e testes passam no host de desenvolvimento | Em andamento; dependências externas faltam neste host |
| 1. Contrato de comando e safety | Fontes separadas, arbitragem e saída segura testadas em simulação | Próxima |
| 2. TF e odometria | Autoridades e fonte consumida pelo Nav2 ficam inequívocas | Planejada |
| 3. Simulação integrada | Gazebo, EKF, SLAM e Nav2 passam um cenário reproduzível | Planejada |
| 4. Sensores reais | LiDAR e D455 têm TF, frequência e calibração aceitos | Parcial; bringup de bancada existe |
| 5. Comunicação industrial | NUC lê estado do CLP por Modbus TCP com mapa versionado | Planejada |
| 6. Tração real controlada | Comando seguro chega aos quatro drives, com feedback e E-stop | Planejada |
| 7. Localização e navegação reais | Mapear, localizar e navegar no ambiente físico | Planejada |
| 8. Commissioning | Checklists, rollback e critérios operacionais aprovados | Planejada |

## 0. Baseline do Workspace

Será feito:

- instalar dependências declaradas com `rosdep`;
- executar build limpo dos oito pacotes;
- rodar testes Python, CMake/ament e checagem de documentação;
- registrar versões de ROS, RMW, Gazebo e dependências críticas;
- decidir a licença antes de distribuir o workspace.

Critério de saída: `./tools/ws.bash doctor`, `build`, `test` e `docs` terminam
sem falha de código. Restrições externas, como schema XML indisponível por
falta de rede, devem ficar identificadas separadamente.

## 1. Contrato de Comando e Safety

Será feito:

- separar entradas de Nav2, teleop e validação;
- criar arbitragem com prioridade e timeout definidos;
- usar um tópico distinto para a saída aprovada pelo safety;
- modelar E-stop lógico como estado latched, com reset explícito;
- testar perda de comando, comando inválido, reinício de nó e parada.

Critério de saída: nenhum produtor publica diretamente no backend e a perda de
qualquer fonte leva a zero de forma determinística. O watchdog atual não atende
esse gate porque assina e publica no mesmo `/cmd_vel`.

## 2. TF e Odometria

Será feito:

- escolher a autoridade de `odom -> base_footprint`;
- decidir se Nav2 consumirá `/odom` ou `/odometry/filtered`;
- medir covariâncias e revisar a confiança em yaw e aceleração da IMU;
- definir a autoridade TF da D455 entre URDF e driver;
- adicionar testes de conectividade e duplicidade de frames.

Critério de saída: árvore `map -> odom -> base_footprint -> base_link ->
sensores` conectada, sem autoridades concorrentes, e contrato de odometria
registrado em [interfaces](architecture/interface_contracts.md).

## 3. Simulação Integrada

Será feito:

- instalar e fixar as dependências Jazzy do Gazebo, Nav2, localization e SLAM;
- revisar plugins e parâmetros do Nav2 para a distribuição usada;
- criar um perfil `base-only` sem Nav2 para ensaios isolados de comando;
- validar cinemática Mecanum, movimento lateral e rotação;
- transformar o validador Mecanum em teste com tolerâncias e término pass/fail;
- criar um cenário repetível de spawn, mapeamento e navegação;
- registrar bag e métricas de frequência, TF e chegada ao objetivo.

Critério de saída: um operador novo reproduz o cenário a partir do README, sem
editar YAMLs durante a execução, e os critérios em `docs/validation/` passam.

## 4. Sensores Reais

Será feito:

- estabilizar rede e perda de pacotes do OLEI;
- verificar geometria, limites e orientação do `/scan`;
- calibrar a montagem e TF da D455;
- selecionar e caracterizar a fonte de IMU real;
- medir frequência, largura de banda, timestamp e uso de CPU/USB;
- criar parâmetros `real` próprios para localização.

Critério de saída: checklist de bancada aprovado em mais de uma execução, TF
físico medido e dados gravados suficientes para desenvolvimento offline.

## 5. Comunicação Industrial

Será feito:

- obter e versionar o mapa oficial de registradores do Delta AS228T;
- definir endianness, escala, unidade, frequência e timeout;
- implementar primeiro um cliente somente leitura;
- simular indisponibilidade, valor fora de faixa e reconexão;
- separar estado de comunicação, estado dos drives e permissões de movimento.

Critério de saída: leitura repetível em bancada, sem comando de movimento, com
logs e tratamento de falha. Escrita Modbus só entra após revisão conjunta de
software, elétrica, CLP e safety.

## 6. Tração Real Controlada

Será feito:

- integrar o backend industrial ao `ros2_control` ou ao contrato aprovado;
- validar sinais, sentido e escala com rodas suspensas;
- confirmar estados CANopen/CiA 402, encoder e falhas dos quatro drives;
- integrar E-stop físico, enable, timeout e parada do CLP;
- executar ensaios graduais com área isolada e observador.

Critério de saída: falhas de NUC, rede, CLP, drive e fonte de comando levam ao
estado seguro; só então o robô toca o chão com tração habilitada.

## 7. Localização e Navegação Reais

Será feito:

- gerar e revisar o mapa do ambiente;
- selecionar SLAM para mapeamento e AMCL/localização para operação;
- ajustar EKF, footprint, costmaps e limites para a geometria medida;
- validar recuperação, obstáculo, perda de localização e retorno à parada;
- criar missões e waypoints somente após a base estar estável.

Critério de saída: repetibilidade de pose e objetivos dentro das tolerâncias do
projeto, sem colisão ou bypass do safety.

## 8. Commissioning

Será feito:

- consolidar sequência de energização e desligamento;
- definir inspeção pré-operação e rollback por camada;
- registrar versões, parâmetros aprovados e mapa liberado;
- treinar operação, recuperação e coleta de evidências;
- consolidar backup, manutenção e suporte operacional.

Critério de saída: checklists de aceite assinados pelos responsáveis do
projeto e procedimento reproduzível em uma instalação limpa.

## Decisões Que Precisam de Dono

| Decisão | Impacto |
| --- | --- |
| Licença do workspace | Manifests ainda usam marcador `TODO` |
| Autoridade de odometria/TF | Bloqueia EKF e Nav2 confiáveis |
| Nomes finais da cadeia de comando | Bloqueia integração do safety |
| Backend entre ROS 2, Modbus e CLP | Define interfaces de hardware e testes |
| Mapa de registradores e lógica do CLP | Bloqueia comunicação industrial segura |
| Critérios quantitativos de aceite | Bloqueia liberação entre fases |

Não há datas artificiais neste arquivo. Prazo deve ser associado a uma fase
somente depois de dependências, responsável e critério de aceite estarem
definidos.
