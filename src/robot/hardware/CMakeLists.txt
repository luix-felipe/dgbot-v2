cmake_minimum_required(VERSION 3.8)
project(dgbot_hardware)

if(CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

find_package(ament_cmake REQUIRED)
find_package(geometry_msgs REQUIRED)
find_package(nav_msgs REQUIRED)
find_package(rclcpp REQUIRED)
find_package(sensor_msgs REQUIRED)
find_package(tf2_msgs REQUIRED)

option(
  DGBOT_ENABLE_SAFETY_MOTION_TESTS
  "Register isolated mock-backend Sprint 10 safety acceptance"
  OFF
)

add_executable(
  motion_validator
  src/motion_validator.cpp
)

target_include_directories(
  motion_validator
  PRIVATE include
)

ament_target_dependencies(
  motion_validator
  geometry_msgs
  nav_msgs
  rclcpp
  sensor_msgs
  tf2_msgs
)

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
  if(DGBOT_ENABLE_SAFETY_MOTION_TESTS)
    ament_add_pytest_test(
      test_safety_motion_runtime
      validation/test_safety_motion_runtime.py
      TIMEOUT 180
    )
  endif()
endif()

install(
  TARGETS motion_validator
  DESTINATION lib/${PROJECT_NAME}
)

install(
  DIRECTORY include/
  DESTINATION include
)

install(
  FILES README.md
  DESTINATION share/${PROJECT_NAME}
)

install(
  DIRECTORY config launch urdf
  DESTINATION share/${PROJECT_NAME}
)

ament_package()
