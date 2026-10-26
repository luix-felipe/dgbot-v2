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
find_package(hardware_interface REQUIRED)
find_package(pluginlib REQUIRED)
find_package(rclcpp_lifecycle REQUIRED)

add_library(traction STATIC src/traction.cpp src/traction_transport.cpp src/traction_worker.cpp)
set_target_properties(traction PROPERTIES POSITION_INDEPENDENT_CODE ON)
target_include_directories(traction PUBLIC include)
target_link_libraries(traction PUBLIC yaml-cpp PkgConfig::LIBMODBUS Threads::Threads)
add_library(dgbot_system SHARED src/dgbot_system.cpp)
target_include_directories(dgbot_system PUBLIC include)
target_link_libraries(dgbot_system traction)
ament_target_dependencies(dgbot_system hardware_interface pluginlib rclcpp rclcpp_lifecycle diagnostic_msgs std_srvs)
pluginlib_export_plugin_description_file(hardware_interface dgbot_hardware_plugins.xml)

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
  ament_add_gtest(test_traction test/test_traction.cpp)
  target_link_libraries(test_traction traction)
  target_compile_definitions(test_traction PRIVATE
    TRACTION_TEST_POLICY="${CMAKE_CURRENT_SOURCE_DIR}/config/traction_synthetic.yaml")
  option(DGBOT_ENABLE_TRACTION_TESTS "Register synthetic loopback-only Sprint 13 gates" OFF)
  if(DGBOT_ENABLE_TRACTION_TESTS)
    add_executable(traction_fixture test/traction_fixture_main.cpp)
    target_link_libraries(traction_fixture traction)
    ament_add_gtest(test_traction_runtime test/test_traction_runtime.cpp TIMEOUT 90)
    target_link_libraries(test_traction_runtime traction)
    ament_add_gtest(test_dgbot_system_runtime test/test_dgbot_system_runtime.cpp TIMEOUT 90)
    target_link_libraries(test_dgbot_system_runtime traction)
    ament_target_dependencies(test_dgbot_system_runtime hardware_interface pluginlib rclcpp std_srvs)
    target_compile_definitions(test_dgbot_system_runtime PRIVATE
      TRACTION_TEST_POLICY="${CMAKE_CURRENT_SOURCE_DIR}/config/traction_synthetic.yaml")
    ament_add_pytest_test(test_traction_chain_runtime validation/test_traction_chain_runtime.py
      TIMEOUT 180 ENV "DGBOT_TRACTION_FIXTURE=$<TARGET_FILE:traction_fixture>")
  endif()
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

install(TARGETS dgbot_system LIBRARY DESTINATION lib)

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
