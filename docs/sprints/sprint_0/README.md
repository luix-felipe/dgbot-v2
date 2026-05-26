# Sprint 0 — Infraestrutura Base

## Objetivo

Estruturar o ambiente de desenvolvimento e padronizar o workspace ROS 2.

## Estado

Concluida.

## Escopo Tecnico

- Instalacao Ubuntu 24.04.
- Instalacao ROS 2 Jazzy.
- Instalacao Gazebo Harmonic.
- Configuracao GitHub.
- Estrutura workspace `~/dgbot/dgbot_ws`.
- Organizacao dos pacotes.
- Integracao VSCode.
- Configuracao `colcon`.
- Estrutura inicial de launches.

## Entregas

- Workspace funcional.
- Build completo.
- Execucao basica ROS 2.
- Integracao Gazebo <-> ROS.
- Repositorio Git organizado.

## Pacotes Criados

- `dgbot_description`
- `dgbot_bringup`
- `dgbot_navigation`
- `dgbot_localization`
- `dgbot_hardware`
- `dgbot_interfaces`
- `dgbot_sensors`
- `dgbot_safety`
- `dgbot_cloud`

## Criterios de Aceite

- `colcon build` sem erro.
- `source install/setup.bash` funcional.
- Gazebo abre corretamente.
- RViz abre corretamente.

## Artefatos

- README inicial.
- Arvore do workspace.
- Documentacao de setup.
