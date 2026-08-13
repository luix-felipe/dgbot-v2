cmake_minimum_required(VERSION 3.8)
project(dgbot_sensors)

find_package(ament_cmake REQUIRED)

if(BUILD_TESTING)
  find_package(ament_cmake_pytest REQUIRED)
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

ament_package()
