# Sprint 6 — Tracao Real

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
