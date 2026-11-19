cmake_minimum_required(VERSION 3.8)
project(dgbot_localization)

find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(rcl_interfaces REQUIRED)
find_package(diagnostic_msgs REQUIRED)
find_package(nav_msgs REQUIRED)
find_package(sensor_msgs REQUIRED)
find_package(std_msgs REQUIRED)
find_package(tf2_msgs REQUIRED)
find_package(geometry_msgs REQUIRED)
find_package(builtin_interfaces REQUIRED)
find_package(rosgraph_msgs REQUIRED)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
if(CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

add_executable(localization_health_monitor src/localization_health_monitor.cpp)
target_include_directories(localization_health_monitor PRIVATE include)
ament_target_dependencies(
  localization_health_monitor rclcpp diagnostic_msgs nav_msgs sensor_msgs std_msgs tf2_msgs
  geometry_msgs builtin_interfaces
)
add_executable(timing_recorder src/timing_recorder.cpp)
target_include_directories(timing_recorder PRIVATE include)
ament_target_dependencies(timing_recorder rclcpp rcl_interfaces diagnostic_msgs nav_msgs sensor_msgs
  std_msgs tf2_msgs rosgraph_msgs builtin_interfaces)

# Simulation tests require DDS/Gazebo sockets and graphics-driver access.
option(DGBOT_ENABLE_SIM_TESTS "Register the isolated headless Sprint 7 gate" OFF)
option(DGBOT_ENABLE_MAPPING_TESTS "Register the isolated headless Sprint 8 gate" OFF)

if(BUILD_TESTING)
  find_package(ament_cmake_gtest REQUIRED)
  find_package(robot_localization REQUIRED)
  find_package(Eigen3 REQUIRED)
  # Deterministic in-memory replay of the upstream filter; never creates a ROS
  # context, node, socket, TF authority, command source or external bag reader.
  ament_add_gtest(test_ekf_replay test/test_ekf_replay.cpp TIMEOUT 30)
  target_include_directories(test_ekf_replay PRIVATE include)
  ament_target_dependencies(test_ekf_replay rclcpp robot_localization)
  # Jazzy exports rl_lib through LIBRARIES, whereas its modern targets only
  # cover generated ROS interfaces. Link the upstream core export explicitly.
  target_link_libraries(test_ekf_replay Eigen3::Eigen ${robot_localization_LIBRARIES})
  target_compile_definitions(test_ekf_replay PRIVATE
    DGBOT_EKF_CONFIG="${CMAKE_CURRENT_SOURCE_DIR}/config/ekf.yaml"
    DGBOT_HEALTH_CONFIG="${CMAKE_CURRENT_SOURCE_DIR}/config/health.yaml"
    DGBOT_RL_VERSION="${robot_localization_VERSION}")
  ament_add_gtest(test_acquisition test/test_acquisition.cpp)
  target_include_directories(test_acquisition PRIVATE include)
  ament_add_gtest(test_timing_trace test/test_timing_trace.cpp)
  target_include_directories(test_timing_trace PRIVATE include)
  add_executable(tf_authority_probe validation/tf_authority_probe.cpp)
  ament_target_dependencies(tf_authority_probe rclcpp tf2_msgs)
  install(TARGETS tf_authority_probe DESTINATION lib/${PROJECT_NAME})
  find_package(ament_cmake_pytest REQUIRED)
  ament_add_pytest_test(test_ekf_config test/test_ekf_config.py)
  ament_add_pytest_test(test_localization_launch test/test_localization_launch.py)
  ament_add_pytest_test(test_localization_rviz test/test_localization_rviz.py)
  ament_add_pytest_test(test_localization_health test/test_localization_health.py)
  ament_add_pytest_test(test_harness_timing test/test_runtime_timing.py)
  ament_add_pytest_test(test_mapping_config test/test_mapping_config.py)
  ament_add_pytest_test(test_mapping_bundle test/test_mapping_bundle.py)
  ament_add_pytest_test(test_mapping_runner test/test_mapping_runner.py)
  if(DGBOT_ENABLE_SIM_TESTS)
    ament_add_pytest_test(
      test_localization_runtime validation/test_localization_runtime.py TIMEOUT 420
    )
  endif()
  if(DGBOT_ENABLE_MAPPING_TESTS)
    ament_add_pytest_test(
      test_mapping_runtime validation/test_mapping_runtime.py TIMEOUT 1200
    )
  endif()
endif()

install(FILES README.md DESTINATION share/${PROJECT_NAME})
install(DIRECTORY include/ DESTINATION include)
ament_export_include_directories(include)
install(DIRECTORY config launch rviz DESTINATION share/${PROJECT_NAME}
  PATTERN "__pycache__" EXCLUDE
  PATTERN "*.pyc" EXCLUDE)
install(TARGETS localization_health_monitor timing_recorder DESTINATION lib/${PROJECT_NAME})
install(PROGRAMS scripts/save_mapping_bundle.py
  DESTINATION lib/${PROJECT_NAME} RENAME save_mapping_bundle)

ament_package()
