# Sprint 7 — Sensores Reais

## Objetivo

Integrar sensores fisicos ao robo.

## Estado

Planejada.

## Sensores

- OLEI LR-1BS5H.
- Intel RealSense D455.

## Escopo Tecnico

- Driver LiDAR.
- Driver camera.
- Calibracao TF.
- Sincronizacao temporal.

## Entregas

- `/scan` real.
- RGB/depth.
- TF calibrada.

## Criterios de Aceite

- Scan estavel.
- Sem drift severo.
- Baixa perda de pacote.

## Observacoes

- LiDAR invertido continua valido.
- Manter `laser_frame`.
