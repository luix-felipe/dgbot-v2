# Relatório — Sprint 12: comunicação industrial somente leitura

**Data:** 23 de outubro de 2026  
**Estado:** software aprovado offline; Sprint 12 em andamento por aceite físico pendente  
**CLP físico acessado:** não  
**Escrita/torque autorizados:** não

## Entrega implementada

- Parser C++ de mapa schema 1, tipos, ordens, bits, escalas, faixas e evidência.
- Cliente Modbus TCP FC03/FC04, sem API de escrita ou requisição arbitrária.
- Nó C++ `plc_monitor`, cinco diagnósticos e consulta somente leitura.
- Worker de I/O com prazos, reconexão limitada e configuração imutável.
- Servidor C++ sintético, restrito ao loopback, com injeção de falhas.
- Launch Python isolado de comissionamento; não carrega ou arma controladores.

O primeiro valor de heartbeat só estabelece uma referência. É necessário
observar mudança para declarar vida do CLP, tanto na partida quanto depois de
reconectar. Conexão TCP ou um valor congelado não bastam. A fixture permite
validar sinais negativos, encoders de 32 bits com ordem de palavras declarada
e float de tensão, sem apresentá-los como calibração física.

O monitor só inicia após o mock confirmar bind; conflito de porta não permite
consulta a outro listener. O perfil físico exige mapa aprovado, destino,
unit ID, autorização de leitura e política física explícitos, sem herdar
os tempos do mock. O grafo de movimento também recusa um monitor industrial
já existente, inclusive iniciado diretamente sem o lock de launch.

## Evidências de aceite offline

Build dos sete pacotes concluído, com rebuild das últimas verificações de
endereço. A suíte padrão passou com **218 testes, zero erros/falhas/skips**,
incluindo 17 casos C++ de mapa/codec/transporte e 21 de preflight industrial.
O launch de comissionamento também expôs os oito argumentos em `--show-args`.

| Gate dinâmico | Resultado |
|---|---|
| Comunicação industrial em TCP loopback e DDS isolado | 16/16 casos em 54,19 s |
| Regressão dos perfis mock da Sprint 11 | 5/5 casos em 50,01 s; 5 casos sim não selecionados |

O gate industrial validou pelo menos 100 ciclos nominais, 13 modos de falha
e recuperação, avanço obrigatório do heartbeat na partida/reconexão,
configuração imutável, rejeição de duplicata, conflito de porta, isolamento de
autoridade de movimento e configuração inválida recusada antes de TCP.

O último snapshot do cenário de operação/falha registrou **775 requisições
FC03 + 152 FC04 e zero funções de escrita/inesperadas**. Um teste separado
enviou intencionalmente FC06/FC16/FC23 ao mock para confirmar a rejeição, sem
alterar seus dados. Esse tráfego negativo não veio do cliente de produção.

Métricas observadas na bancada, não limites físicos aprovados:

- consulta de saúde sem servidor: `0,02147 s`;
- timeout até diagnóstico observado: `0,26752 s`;
- heartbeat congelado até diagnóstico observado: `0,86689 s`;
- encerramento do launch durante timeout de leitura: `0,41546 s`.

As detecções são medidas depois da confirmação do seletor do mock e incluem
publicação/recepção de diagnóstico. Não medem parada física nem certificam
uma cadeia de segurança. O cliente não controla atuadores.

A regressão mock confirmou descrição/base, E-stop/reset/rearme, shutdown
durante movimento em loopback, recusa de segundo perfil e timeout de partida.
Gazebo e a regressão dinâmica Nav2 não foram repetidos nesta sprint; seus
relatórios anteriores não foram promovidos a evidências novas.

Resumos versionados: [industrial](sprint12/industrial-summary.json),
[bringup mock](sprint12/bringup-mock-summary.json) e
[manifesto/versões/hashes](sprint12/manifest.json). Logs completos locais
ficaram em `/tmp/dgbot-sprint12.Im4hTc`; são temporários, não versionados.

## Pendências que impedem o aceite integral

| Entrega/gate | Situação |
|---|---|
| Schema, cliente, diagnóstico e bancada sintética | Implementados e aprovados offline |
| Mapa oficial versionado do Delta AS228T | Não fornecido; nenhum endereço físico inventado |
| Programa/versão carregada do CLP e identificação dos drives | Não confirmados |
| Leitura física repetível e confronto com ferramenta de engenharia | Não executados |
| Confirmação elétrica/CLP de ausência de torque e efeitos de conexão/leitura | Não executada |
| Revisão conjunta de software, elétrica, automação e safety | Pendente |
| Escrita industrial, plugin real e tração | Fora do escopo; não liberados |

Não se declara a Sprint 12 concluída apenas pelo mock. A versão do programa
no diagnóstico é a esperada no mapa, não uma identificação obtida do CLP.
Dados de blocos diferentes não têm garantia de snapshot atômico. Os parâmetros
temporais da fixture são baselines de teste, não limites físicos aprovados.

Arquitetura: [comunicação industrial](../architecture/industrial.md).
Reprodução e checklist físico: [validação industrial](industrial.md).
