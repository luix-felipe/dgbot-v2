# Sprint 4 — Arquitetura Hibrida SIM/REAL

## Objetivo

Separar arquitetura de simulacao e hardware real.

## Estado

Planejada.

## Escopo Tecnico

- Modos:
  - `sim`
  - `real`
  - `hybrid`
- Desacoplamento de hardware.
- Launch modular.
- Parametros separados.

## Entregas

- `mode:=sim`
- `mode:=real`
- `mode:=hybrid`
- Hardware abstraction layer.

## Arquitetura

`sim`:

- Gazebo + `fake_hardware`.

`real`:

- Drivers reais + Modbus + CANopen.

`hybrid`:

- Sensores reais + fisica simulada.

## Criterios de Aceite

- Mesma API ROS nos 3 modos.
- Troca de modo sem alterar Nav2/SLAM.
