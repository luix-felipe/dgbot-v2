# Sprint 5 — Comunicacao Industrial

> **Planejamento histórico, não contrato de I/O.** Endereços `D*`, heartbeat,
> escalas, word order e permissões abaixo são hipóteses ainda não confirmadas
> por manual/versionamento do CLP. Nenhum deles deve orientar escrita até haver
> uma tabela de registradores revisada e validada somente em leitura.

## Objetivo

Integrar NUC <-> CLP <-> CANopen.

## Estado

Planejada.

## Referencia

Manual Modbus TCP <-> CANopen AS228T.

Orientacao funcional mais recente:

```text
docs/hardware/professor_clp_motion_guidance_2026-07-08.md
```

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
