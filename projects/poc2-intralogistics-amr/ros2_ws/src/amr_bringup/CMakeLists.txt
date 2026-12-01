cmake_minimum_required(VERSION 3.8)
project(amr_bringup)

find_package(ament_cmake REQUIRED)

# Launch files, EKF config, the warehouse world and the robot model are copied into the install share folder,
# where the launch files find them with get_package_share_directory().
install(DIRECTORY launch config worlds models maps
  DESTINATION share/${PROJECT_NAME})

ament_package()
