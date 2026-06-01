# Sprint 10 — Seguranca Industrial

## Objetivo

Implementar robustez industrial.

## Estado

Prototipo inicial.

## Escopo Tecnico

- Watchdog completo.
- Fail-safe.
- Timeout sensores.
- Parada segura.
- Monitoramento.

## Entregas

- Safe stop.
- Degradacao controlada.
- Logs de falha.

## Criterios de Aceite

- Falha segura.
- Parada controlada.
- Comportamento previsivel.

## Progresso Atual

- Existe um watchdog inicial em `src/dgbot_safety/src/watchdog.cpp`.
- O watchdog observa `/cmd_vel`, publica `/emergency_stop` e tenta forcar
  comando zero em timeout.

## Pendencias

- Integrar safety com CLP e E-stop fisico.
- Evitar arquitetura final com publicacao e assinatura no mesmo `/cmd_vel`.
- Definir cadeia segura de comando: Nav2 -> safety -> hardware.
- Adicionar watchdog industrial por registrador no CLP.
- Validar fail-safe com atuadores reais desenergizados/suspensos.
