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
find_package(rcl_interfaces REQUIRED)
find_package(sensor_msgs REQUIRED)
find_package(tf2_msgs REQUIRED)
find_package(diagnostic_msgs REQUIRED)
find_package(std_srvs REQUIRED)
find_package(yaml-cpp REQUIRED)
find_package(PkgConfig REQUIRED)
pkg_check_modules(LIBMODBUS REQUIRED IMPORTED_TARGET libmodbus)
find_package(Threads REQUIRED)

add_library(industrial_readonly STATIC src/industrial_map.cpp src/industrial_transport.cpp)
target_include_directories(industrial_readonly PUBLIC include)
target_link_libraries(industrial_readonly PUBLIC yaml-cpp PkgConfig::LIBMODBUS)
foreach(executable plc_monitor plc_mock_server)
  add_executable(${executable} src/${executable}.cpp)
  target_link_libraries(${executable} industrial_readonly Threads::Threads)
  ament_target_dependencies(${executable} rclcpp rcl_interfaces diagnostic_msgs std_srvs)
endforeach()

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
  find_package(ament_cmake_gtest REQUIRED)
  ament_add_gtest(test_motion_expectations test/test_motion_expectations.cpp)
  target_include_directories(test_motion_expectations PRIVATE include)
  ament_add_pytest_test(test_geometry_contract test/test_geometry_contract.py)
  option(DGBOT_ENABLE_MECANUM_TESTS "Register isolated mock combined-motion gates" OFF)
  if(DGBOT_ENABLE_MECANUM_TESTS)
    ament_add_pytest_test(test_mecanum_runtime validation/test_mecanum_runtime.py TIMEOUT 180)
  endif()
  ament_add_gtest(test_industrial_map test/test_industrial_map.cpp)
  target_link_libraries(test_industrial_map industrial_readonly)
  target_compile_definitions(test_industrial_map PRIVATE
    INDUSTRIAL_TEST_MAP="${CMAKE_CURRENT_SOURCE_DIR}/config/industrial_mock_map.yaml")
  ament_add_pytest_test(test_industrial_launch test/test_industrial_launch.py)
  option(DGBOT_ENABLE_INDUSTRIAL_TESTS "Register loopback-only Sprint 12 TCP/DDS gates" OFF)
  if(DGBOT_ENABLE_INDUSTRIAL_TESTS)
    ament_add_pytest_test(test_industrial_runtime validation/test_industrial_runtime.py TIMEOUT 300)
  endif()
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
  TARGETS motion_validator plc_monitor plc_mock_server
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
