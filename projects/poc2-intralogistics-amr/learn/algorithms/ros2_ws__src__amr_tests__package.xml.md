# Algorithm card: ros2_ws/src/amr_tests/package.xml

## 1. Purpose

Declare the amr_tests package to ROS 2 (colcon): its name, what it needs to run, and what its tests need, so the build and the test runner install the right tools before they run the tests.

## 2. Inputs and outputs

- Input: this XML file, read by colcon during the build and by the test runner.
- Output: a dependency list. Build tool: ament_cmake. Run-time packages: amr_bringup, nav2_simple_commander, geometry_msgs, nav_msgs, sensor_msgs, tf2_ros, rclpy, launch, launch_ros, ros_gz_sim. Test packages: ament_cmake_pytest, launch_testing, launch_testing_ament_cmake, launch_testing_ros, python3-yaml.

## 3. Algorithm

1. Read the package name, version and maintainer; colcon uses the name to find the folder. `ros2_ws/src/amr_tests/test_nav_config.py:load`
2. Read the build tool: ament_cmake, so CMakeLists.txt decides what to build and test; the config tests run under pytest. `ros2_ws/src/amr_tests/test_nav_config.py:test_nav2_params_load_with_required_keys`
3. Read the run-time dependencies: colcon makes sure these are built before amr_tests and present when it runs. The launch test uses the amr_bringup launch file and Nav2's commander. `ros2_ws/src/amr_tests/test_navigation.py:generate_test_description`
4. Read the test dependencies: these are needed only when tests are built and run, so the normal runtime install stays small. The launch test runner and the ROS node interface are used here. `ros2_ws/src/amr_tests/test_navigation.py:Recorder`
5. Read the export block: this package holds no code to install for others, so it exports only its build type. `ros2_ws/src/amr_tests/test_nav_config.py:test_zone_points_match_decisions_yaml`

## 4. Parameters and decisions

- License Apache-2.0 and maintainer e-mail: coder choice, matching the other ROS packages in the plan.
- Version 0.1.0: coder choice.
- Dependency list: taken from what test_navigation.py and test_nav_config.py import. Coder choice (2026-11-05).

## 5. What breaks

- A dependency missing here but used in a test: the test fails at import on the PC, with "No module named ...".
- amr_bringup missing from the dependency list: colcon may build amr_tests before the config and launch files exist, so the launch test cannot find nav.launch.py.
- A test package listed as run-time: the install grows, and nothing is wrong for the tests. A test package missing from the test list: colcon test skips the launch test.
- Format or name typo: colcon does not find the package at all, so no test runs and nothing reports the error.

## 6. Diagram

```mermaid
flowchart TD
    P[package.xml] --> B[build tool: ament_cmake]
    P --> R[run-time packages]
    P --> T[test packages]
    R --> A[amr_bringup and Nav2 libraries]
    T --> L[launch_testing and pytest]
```
