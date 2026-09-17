cmake_minimum_required(VERSION 3.8)
project(dgbot_localization)

find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(diagnostic_msgs REQUIRED)
find_package(nav_msgs REQUIRED)
find_package(sensor_msgs REQUIRED)
find_package(std_msgs REQUIRED)
find_package(tf2_msgs REQUIRED)
find_package(geometry_msgs REQUIRED)
find_package(builtin_interfaces REQUIRED)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
if(CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

add_executable(localization_health_monitor src/localization_health_monitor.cpp)
ament_target_dependencies(
  localization_health_monitor rclcpp diagnostic_msgs nav_msgs sensor_msgs std_msgs tf2_msgs
  geometry_msgs builtin_interfaces
)

# Simulation tests require DDS/Gazebo sockets and graphics-driver access.
option(DGBOT_ENABLE_SIM_TESTS "Register the isolated headless Sprint 7 gate" OFF)

if(BUILD_TESTING)
  find_package(ament_cmake_pytest REQUIRED)
  ament_add_pytest_test(test_ekf_config test/test_ekf_config.py)
  ament_add_pytest_test(test_localization_launch test/test_localization_launch.py)
  ament_add_pytest_test(test_localization_rviz test/test_localization_rviz.py)
  ament_add_pytest_test(test_localization_health test/test_localization_health.py)
  if(DGBOT_ENABLE_SIM_TESTS)
    ament_add_pytest_test(
      test_localization_runtime validation/test_localization_runtime.py TIMEOUT 240
    )
  endif()
endif()

install(FILES README.md DESTINATION share/${PROJECT_NAME})
install(DIRECTORY config launch rviz DESTINATION share/${PROJECT_NAME})
install(TARGETS localization_health_monitor DESTINATION lib/${PROJECT_NAME})

ament_package()
