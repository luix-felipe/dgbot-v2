# Validação industrial — Sprint 12

## Bancada offline

```bash
sudo apt-get install libmodbus-dev libyaml-cpp-dev
source /opt/ros/jazzy/setup.bash
colcon build --symlink-install
source install/setup.bash
ros2 launch dgbot_bringup commissioning.launch.py
```

Esse comando inicia apenas servidor sintético e monitor em TCP loopback,
usando relógio do sistema. Não executa Gazebo nem movimenta mock de rodas.
Use domínio DDS exclusivo e não redirecione essa porta para hardware.
É possível selecionar uma porta não privilegiada com `port:=15021`.

```bash
ros2 topic echo /diagnostics
ros2 service call /hardware/plc/health std_srvs/srv/Trigger '{}'
ros2 topic echo /hardware/plc_mock/status
ros2 param set /plc_mock_server fault freeze_heartbeat
ros2 param set /plc_mock_server fault nominal
```

Falhas disponíveis: `disconnect`, `timeout`, `truncated`, `exception`,
`wrong_transaction`, `wrong_byte_count`, `out_of_range`, `invalid_float`,
`freeze_heartbeat`, `missing_drive`, `fault_drive`, `drive_not_ready` e
`stopped_plc`. `nominal` restaura a fixture. Apenas esse parâmetro do servidor
é mutável; configuração do monitor não é mutável. Ctrl+C encerra ambos os
processos; não existe serviço de armamento nesse perfil.

## Testes automatizados

```bash
colcon test
colcon test-result --verbose
export DGBOT_VALIDATION_DIR="$PWD/log/validation/sprint12"
PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -p no:cacheprovider -q -s -x \
  src/robot/hardware/validation/test_industrial_runtime.py
```

O gate TCP/DDS é opt-in: `-DDGBOT_ENABLE_INDUSTRIAL_TESTS=ON` o registra no
CTest. Em sandbox, pode exigir liberação de sockets locais. O runner usa
porta loopback e domínio DDS próprios por cenário, salva JSON/logs e encerra
somente seus processos. A fixture de escrita intencional envia FC06/FC16/FC23
**ao servidor de teste**, para confirmar a rejeição; isso não é escrita do
cliente de produção nem teste autorizado em um CLP.

Aceite offline exige: decodificação dos dados conhecidos, pelo menos 100
ciclos nominais, detecção e recuperação das falhas, zero funções de escrita
recebidas durante a operação do cliente, serviço de saúde responsivo sem
servidor, configuração inválida recusada antes de TCP, partida recusada em
grafo ocupado, rejeição de duplicata e encerramento com leitura pendente.

## Etapa física — ainda não autorizada por este relatório

Antes de qualquer execução física, obter e revisar:

1. modelo/firmware do CLP e drives, programa carregado e sua versão;
2. mapa oficial: conversão para endereço PDU, funções, bits, tipos, ordens,
   escalas, unidades, intervalos e efeitos de leitura;
3. IP/porta/unit ID, segmentação de rede e taxa de consulta permitida;
4. política temporal física medida/revisada, sem herdar a fixture;
5. diagrama elétrico e procedimento independente do ROS para impedir torque;
6. confirmação de que conexão/leitura/reconexão não altera saídas/permissivos.

O mapa físico deverá usar `kind: physical`, evidência revisada e
`approved: true`. Isso registra aprovação humana; não a substitui. A política
física deverá declarar `policy_kind: physical`, `use_sim_time: false` e todos
os parâmetros temporais. IPs e arquivos locais não devem entrar no Git.

O launch físico exige explicitamente `transport:=physical_tcp`,
`start_mock:=false`, `allow_physical_reads:=true`, `map_file`, `config_file`,
`host`, `port` e `unit_id`. Não há arquivo físico de exemplo pronto para
executar, nem endereço preenchido por hipótese.

Na bancada liberada, confrontar valores com a ferramenta do CLP, medir
latência/perdas/carga de polling e repetir desconexão, programa congelado e
reconexão sob procedimento aprovado. Confirmar ausência de torque e coletar
requisições/diagnósticos. Obter revisão conjunta de software, elétrica,
automação e safety. Nenhum teste de escrita ou movimento pertence a essa
etapa da Sprint 12; isso permanece na Sprint 13 e seus próprios gates.

Arquitetura: [comunicação industrial](../architecture/industrial.md).
Resultado: [relatório da Sprint 12](sprint12-report.md).
