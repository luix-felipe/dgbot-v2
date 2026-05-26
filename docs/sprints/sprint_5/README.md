# Sprint 5 — Comunicacao Industrial

## Objetivo

Integrar NUC <-> CLP <-> CANopen.

## Estado

Planejada.

## Referencia

Manual Modbus TCP <-> CANopen AS228T.

## Escopo Tecnico

- Modbus TCP.
- Watchdog.
- Heartbeat.
- Leitura/escrita de registradores.
- Interface ROS 2 <-> CLP.

## Entregas

- No `dgbot_modbus_driver`.
- Heartbeat `D1503`.
- Watchdog `D1002/D1502`.
- Leitura de status dos 4 eixos.

## Registradores Principais

- `D1000-D1003`
- `D1010-D1089`
- `D1500-D1589`

## Criterios de Aceite

- Comunicacao estavel.
- Leitura continua.
- Timeout detectado corretamente.

## Seguranca

- E-stop obrigatorio.
- Torque desabilitado inicialmente.
