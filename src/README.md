# Pacotes ROS 2

Os pacotes são agrupados por domínio:

- `robot/`: descrição, sensores e hardware;
- `system/`: interfaces, bringup, segurança e cloud;
- `autonomy/`: localização, SLAM e navegação.

Pacotes implementados ou em implementação:

- `robot/description`: `dgbot_description`;
- `robot/hardware`: `dgbot_hardware` (rodas mock/sim e comunicação industrial
  somente leitura validada offline; sem tração ou mapa físico aprovado);
- `robot/sensors`: `dgbot_sensors`;
- `autonomy/localization`: `dgbot_localization`;
- `autonomy/navigation`: `dgbot_navigation` (Sprint 9 validada em simulação).
- `system/safety`: `dgbot_safety` (Sprint 10, segurança lógica).
- `system/bringup`: `dgbot_bringup` (Sprint 11, perfis e supervisão).

`system/interfaces` e `system/cloud` permanecem reservados e
ainda não são pacotes ROS 2.
