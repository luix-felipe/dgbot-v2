cmake_minimum_required(VERSION 3.8)
project(dgbot_hardware)

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(hardware_interface REQUIRED)
find_package(pluginlib REQUIRED)
find_package(rclcpp_lifecycle REQUIRED)

# 1. Comando de Compilação do nosso C++ em uma biblioteca compartilhada (.so)
add_library(dgbot_system SHARED
  src/dgbot_system.cpp
)

# 2. Informa onde estão os nossos cabeçalhos .hpp
target_include_directories(dgbot_system PRIVATE include)

# 3. Assina o vínculo com as bibliotecas nativas do ecossistema ROS 2
ament_target_dependencies(dgbot_system
  rclcpp
  hardware_interface
  pluginlib
  rclcpp_lifecycle
)

# 4. Exporta o XML do plugin
pluginlib_export_plugin_description_file(hardware_interface dgbot_hardware.xml)

# 5. Regras de instalação no HD
install(TARGETS dgbot_system
  DESTINATION lib
)

install(DIRECTORY include/
  DESTINATION include
)

install(DIRECTORY config
  DESTINATION share/${PROJECT_NAME}
)

ament_export_include_directories(include)
ament_export_libraries(dgbot_system)
ament_export_dependencies(rclcpp hardware_interface pluginlib rclcpp_lifecycle)

if(BUILD_TESTING)
  find_package(ament_lint_auto REQUIRED)
  set(ament_cmake_copyright_FOUND TRUE)
  set(ament_cmake_cpplint_FOUND TRUE)
  ament_lint_auto_find_test_dependencies()
endif()

ament_package()
