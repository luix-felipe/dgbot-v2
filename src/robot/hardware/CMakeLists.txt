cmake_minimum_required(VERSION 3.8)
project(dgbot_hardware)

find_package(ament_cmake REQUIRED)

if(BUILD_TESTING)
  find_package(ament_cmake_pytest REQUIRED)
  ament_add_pytest_test(
    test_control_description
    test/test_control_description.py
  )
  ament_add_pytest_test(
    test_control_config
    test/test_control_config.py
  )
  ament_add_pytest_test(
    test_control_launch
    test/test_control_launch.py
  )
endif()

install(
  FILES README.md
  DESTINATION share/${PROJECT_NAME}
)

install(
  DIRECTORY config launch urdf
  DESTINATION share/${PROJECT_NAME}
)

ament_package()
