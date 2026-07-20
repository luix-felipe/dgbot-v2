# Sprint 6 — Tracao Real

> **Planejamento histórico, não procedimento de movimento.** Modo PV, objeto
> `60FFh`, escala e sequência CiA 402 precisam ser confirmados nos manuais exatos
> do CLP e dos drives. Safety, fail-safe e testes sem torque são gates anteriores
> a qualquer comando real.

## Objetivo

Mover o robo fisico usando ROS 2.

## Estado

Planejada.

## Escopo Tecnico

- `/cmd_vel` -> Modbus.
- Cinematica -> rodas reais.
- Encoder real.
- Teleoperacao.

## Modos Utilizados

- CiA 402 PV.
- Velocidade alvo via `60FFh`.

## Entregas

- Avanco real.
- Lateralidade real.
- Rotacao real.
- Parada segura.

## Criterios de Aceite

- Controle estavel.
- Sem runaway.
- Watchdog funcional.

## Riscos Criticos

- Inversao de eixo.
- Sinais Mecanum incorretos.
- Sobrevelocidade.
