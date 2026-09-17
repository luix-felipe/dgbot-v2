cmake_minimum_required(VERSION 3.8)
project(dgbot_description)

find_package(ament_cmake REQUIRED)

if(BUILD_TESTING)
  find_package(ament_cmake_pytest REQUIRED)
  ament_add_pytest_test(test_description test/test_description.py)
  ament_add_pytest_test(
    test_model_description
    test/test_model_description.py
  )
  ament_add_pytest_test(test_simulation test/test_simulation.py)
endif()

install(
  DIRECTORY launch meshes rviz urdf worlds
  DESTINATION share/${PROJECT_NAME}
)

ament_package()
