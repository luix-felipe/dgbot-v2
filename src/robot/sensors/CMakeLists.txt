cmake_minimum_required(VERSION 3.8)
project(dgbot_sensors)

find_package(ament_cmake REQUIRED)
find_package(ament_cmake_python REQUIRED)
find_package(rclcpp REQUIRED)
find_package(sensor_msgs REQUIRED)
find_package(geometry_msgs REQUIRED)
find_package(diagnostic_msgs REQUIRED)
find_package(std_srvs REQUIRED)
find_package(tf2_msgs REQUIRED)
find_package(rcl_interfaces REQUIRED)
find_package(std_msgs REQUIRED)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
if(CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

add_library(olei_packet src/olei_packet.cpp)
target_include_directories(olei_packet PUBLIC
  $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
  $<INSTALL_INTERFACE:include>)

add_library(sensor_health src/health.cpp)
target_include_directories(sensor_health PUBLIC
  $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
  $<INSTALL_INTERFACE:include>)
ament_target_dependencies(sensor_health sensor_msgs geometry_msgs tf2_msgs)
add_executable(sensors_health_monitor src/sensors_health_monitor.cpp)
target_link_libraries(sensors_health_monitor sensor_health)
ament_target_dependencies(sensors_health_monitor rclcpp rcl_interfaces diagnostic_msgs std_srvs std_msgs)
ament_python_install_package(${PROJECT_NAME})

option(DGBOT_ENABLE_SENSOR_TESTS "Register isolated offline sensor DDS/replay gates" OFF)

add_executable(
  rgbd_point_cloud_corrector
  src/rgbd_point_cloud_corrector.cpp
)
ament_target_dependencies(
  rgbd_point_cloud_corrector
  rclcpp
  sensor_msgs
)

if(BUILD_TESTING)
  find_package(ament_cmake_gtest REQUIRED)
  find_package(ament_cmake_pytest REQUIRED)
  ament_add_gtest(test_olei_packet test/test_olei_packet.cpp)
  target_link_libraries(test_olei_packet olei_packet)
  ament_add_gtest(test_sensor_health test/test_sensor_health.cpp)
  target_link_libraries(test_sensor_health sensor_health)
  ament_add_pytest_test(test_sensor_bench test/test_sensor_bench.py)
  if(DGBOT_ENABLE_SENSOR_TESTS)
    ament_add_pytest_test(test_sensors_runtime validation/test_sensors_runtime.py TIMEOUT 180)
  endif()
  ament_add_pytest_test(
    test_sensor_description
    test/test_sensor_description.py
  )
  ament_add_pytest_test(
    test_sensor_bridge
    test/test_sensor_bridge.py
  )
  ament_add_pytest_test(
    test_sensor_launch
    test/test_sensor_launch.py
  )
  ament_add_pytest_test(
    test_factory_profile
    test/test_factory_profile.py
  )
endif()

install(
  FILES README.md
  DESTINATION share/${PROJECT_NAME}
)

install(
  # Runtime resources must be installed for FindPackageShare and ros2 launch.
  DIRECTORY config launch rviz urdf worlds
  DESTINATION share/${PROJECT_NAME}
)

install(
  TARGETS rgbd_point_cloud_corrector sensors_health_monitor
  DESTINATION lib/${PROJECT_NAME}
)

install(TARGETS olei_packet sensor_health ARCHIVE DESTINATION lib LIBRARY DESTINATION lib)
install(DIRECTORY include/ DESTINATION include)

ament_package()
