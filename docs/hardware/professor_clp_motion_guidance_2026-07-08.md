# Orientacao do Professor — Controle de Movimento via CLP

## Registro

Data do registro: 2026-07-08.

Origem: orientacao recente do professor, repassada durante o desenvolvimento do
DGBOT.

## Orientacao Recebida

> "Melhorando o contexto, estou precisando saber bem como isso funciona para
> enviar um codigo em python para o CLP para mudar a posicao e setar valores de
> velocidade. Entao eu preciso pegar esse codigo em python e colocar dentro de
> um no e receber de volta, esse no vai ficar publicando. Entao tambem vou
> precisar de um outro no que vai publicar pra frente e pra tras e criar uma
> funcao que vai receber essa mensagem que habilite para frente e desabilite
> para tras e vice-versa para nao ocorrer um \"choque de comandos\" e tambem
> criar o movimento de parada, esquerda e direita. Por hora focando em pra
> frente e pra tras, mudando o sentido do giro sem parar o motor."

## Interpretacao Atual

O codigo Python nao sera executado dentro do CLP. A interpretacao tecnica e:

```text
no ROS 2 no Intel NUC
  -> recebe/publica comandos ROS
  -> escreve e le valores do CLP via Modbus TCP
  -> CLP executa a logica de movimento
  -> CLP envia comandos aos drives via CANopen
```

A orientacao sugere pelo menos dois papeis ROS 2:

1. No gerador de comandos:
   - publica frente;
   - publica tras;
   - futuramente publica parada, esquerda e direita;
   - pode ser teleop, teste automatico, Nav2 ou outro supervisor.
2. No de interface com o CLP:
   - recebe o comando ROS;
   - aplica intertravamento;
   - converte o comando em registradores Modbus;
   - envia velocidade/posicao ao CLP;
   - le estado, velocidade real, posicao e falhas;
   - publica o retorno no ROS 2.

## Intertravamento Direcional

Frente e tras devem ser mutuamente exclusivos:

```text
frente ativo -> tras obrigatoriamente inativo
tras ativo   -> frente obrigatoriamente inativo
parada       -> frente e tras inativos
```

Esse intertravamento deve existir na camada ROS 2 e tambem ser garantido pelo
CLP. A seguranca nao pode depender apenas do no Python ou da rede.

## Ponto Critico a Esclarecer

A frase "mudando o sentido do giro sem parar o motor" ainda nao e uma
especificacao segura o suficiente para implementacao.

Ela pode significar:

- inverter o sentido sem desabilitar torque/drive;
- comandar uma rampa de velocidade que cruza zero e muda o sinal;
- inverter instantaneamente o setpoint enquanto o eixo ainda esta girando.

A terceira interpretacao nao deve ser implementada sem confirmacao do manual do
drive, limites de corrente/torque, rampas e validacao do responsavel pelo CLP.
O intertravamento deve impedir comandos simultaneos, mas nao substitui uma
transicao de velocidade controlada.

## Relacao com o Validador Mecanum

O `mecanum_motion_validator.py` permanece acima da camada industrial:

```text
validador -> comando ROS -> seletor/safety -> interface Modbus -> CLP
CLP -> retorno Modbus -> odometria/estado ROS -> validador
```

O validador nao deve conhecer enderecos Modbus. Isso permite reutilizar o mesmo
teste nos modos `sim`, `real` e `hybrid`.

Esse é o desenho alvo. O executável atual publica diretamente em `/cmd_vel`,
não possui resultado pass/fail e não pode ser executado com Nav2 ativo. Ele só
poderá participar de HIL/real depois de receber um perfil isolado, passar pela
cadeia de safety e ter critérios automáticos; até lá permanece somente como
evidência histórica de simulação.

## Informacoes Ainda Necessarias

Antes da implementacao real, confirmar:

- se o comando sera discreto (`frente`, `tras`, `parada`) ou continuo
  (`vx`, `vy`, `wz`);
- quem calcula as velocidades das quatro rodas Mecanum;
- registradores de comando, velocidade e posicao;
- formato, sinal, escala, unidade e ordem das words;
- retorno/ACK do comando;
- velocidade real e posicao retornadas;
- heartbeat e timeout;
- rampas de aceleracao, desaceleracao e inversao;
- comportamento do CLP em perda de comunicacao;
- condicoes de enable, stop e E-stop.

## Sequencia Segura Recomendada

1. Criar perfil `base-only` e finalizar o validador apenas em simulacao.
2. Auditar o mapa de registradores e o programa do CLP.
3. Implementar leitura Modbus sem movimento.
4. Validar heartbeat, estados e falhas.
5. Implementar comando de parada.
6. Implementar frente/tras com baixa velocidade e rodas suspensas.
7. Validar inversao com rampa e intertravamento.
8. Somente depois adicionar esquerda, direita e integracao com Nav2.
