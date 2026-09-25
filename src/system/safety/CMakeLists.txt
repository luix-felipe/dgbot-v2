cmake_minimum_required(VERSION 3.8)
project(dgbot_safety)

if(CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

find_package(ament_cmake REQUIRED)
find_package(diagnostic_msgs REQUIRED)
find_package(geometry_msgs REQUIRED)
find_package(rclcpp REQUIRED)
find_package(std_msgs REQUIRED)
find_package(std_srvs REQUIRED)

add_executable(command_safety src/command_safety.cpp)
ament_target_dependencies(
  command_safety
  diagnostic_msgs
  geometry_msgs
  rclcpp
  std_msgs
  std_srvs
)

install(TARGETS command_safety DESTINATION lib/${PROJECT_NAME})
install(DIRECTORY config launch DESTINATION share/${PROJECT_NAME}
  PATTERN "__pycache__" EXCLUDE PATTERN "*.pyc" EXCLUDE)
install(FILES README.md DESTINATION share/${PROJECT_NAME})

option(DGBOT_ENABLE_SAFETY_TESTS "Register isolated DDS Sprint 10 acceptance" OFF)
if(BUILD_TESTING)
  find_package(ament_cmake_pytest REQUIRED)
  ament_add_pytest_test(test_safety_contract test/test_safety_contract.py)
  if(DGBOT_ENABLE_SAFETY_TESTS)
    ament_add_pytest_test(
      test_safety_runtime
      validation/test_safety_runtime.py
      TIMEOUT 180
    )
  endif()
endif()

ament_package()
