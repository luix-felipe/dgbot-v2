# Sprint 4 — Arquitetura Hibrida SIM/REAL

## Objetivo

Separar arquitetura de simulacao e hardware real.

## Estado

Parcial.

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

## Progresso Atual

- Pastas `sim`, `real` e `hybrid` ja existem em pacotes principais.
- `sim.launch.py` foi centralizado em `dgbot_bringup`.
- `real_sensors.launch.py` foi criado para sensores reais sem Gazebo.
- `mecanum_motion_validator` criado em `dgbot_bringup` para validar comandos
  basicos em `/cmd_vel` contra a resposta em `/odom`.
- Baseline de validacao mecanum registrado em
  `docs/validation/mecanum_motion_validator_2026-07-09.md`.

## Pendencias

- Criar `real.launch.py` completo.
- Criar `hybrid.launch.py` por cenario.
- Separar parametros reais de localizacao, navegacao e hardware.
- Garantir a mesma API ROS entre `sim`, `real` e `hybrid`.
- Preparar camada ROS 2 de traducao de comandos para CLP/Modbus mantendo a API
  interna baseada em `/cmd_vel`.
