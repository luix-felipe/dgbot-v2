# Sprint 1 — Cinematica Mecanum + ros2_control

## Objetivo

Implementar o modelo fisico e a cinematica do AMR.

## Estado

Concluida.

## Escopo Tecnico

- URDF/XACRO completo.
- `ros2_control`.
- Transmissao das rodas.
- Cinematica Mecanum.
- Controladores de velocidade.
- Fisica no Gazebo.

## Entregas

- Robo movimentando em simulacao.
- `/cmd_vel`
- `/odom`
- `joint_states`
- TF basica.

## Componentes Principais

- `mecanum_drive_controller`
- `joint_state_broadcaster`
- `ros2_control`

## Criterios de Aceite

- Avanco/recuo.
- Lateralidade.
- Rotacao.
- Odometria consistente.

## Riscos Tratados

- Inversao de roda.
- `wheelbase` incorreto.
- Deslizamento excessivo.
