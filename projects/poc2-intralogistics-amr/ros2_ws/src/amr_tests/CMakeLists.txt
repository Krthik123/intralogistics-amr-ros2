cmake_minimum_required(VERSION 3.8)
project(amr_tests)

find_package(ament_cmake REQUIRED)

if(BUILD_TESTING)
  find_package(ament_cmake_pytest REQUIRED)
  find_package(launch_testing_ament_cmake REQUIRED)

  # Needs no simulator: YAML keys, planner and controller names, zone points, masks.
  ament_add_pytest_test(test_nav_config test_nav_config.py
    TIMEOUT 120)

  # Needs no simulator and starts no node: docking.yaml, the dock pose on the saved map, the launch layout.
  ament_add_pytest_test(test_docking test_docking.py
    TIMEOUT 120)

  # Needs the PC: the simulator must be running first (see PC_CHECKS.md, section B11).
  add_launch_test(test_navigation.py
    TIMEOUT 1200)
endif()

ament_package()
