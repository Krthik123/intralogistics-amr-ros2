# Algorithm card: ros2_ws/src/amr_bringup/package.xml

## 1. Purpose

Declare the `amr_bringup` ROS 2 package: its name, its build type, and every other package its launch files need at run time. ROS reads this file to decide what to build, install and load.

## 2. Inputs and outputs

- Input: the package manifest format 3 (an XML schema from ROS).
- Output: a package entry in the colcon workspace; the names `ros_gz_sim`, `ros_gz_bridge`, `tf2_ros`, `nav2_bringup`, `slam_toolbox`, `robot_localization`, `launch`, `launch_ros`, `python3-yaml` become required at run time.
- Units: none.

## 3. Algorithm

1. Name the package and give its version. colcon finds the package by this name; `ros2 launch amr_bringup` uses it. `ros2_ws/src/amr_bringup/launch/sim.launch.py:generate_launch_description` (the launch file that colcon's package name must match for `ros2 launch`)
2. Set the build type to `ament_cmake`, so colcon runs `CMakeLists.txt` to install the launch, config, world and model folders. `ros2_ws/src/amr_bringup/launch/sim.launch.py:generate_launch_description`
3. Declare the run-time dependencies: the simulator bridge, the TF publisher (`tf2_ros`, which provides the static transforms), Nav2, slam_toolbox, robot_localization, and the launch system. Launch files import from these, so a missing one stops the launch at start-up. `ros2_ws/src/amr_bringup/launch/sim.launch.py:generate_launch_description`
4. Declare `python3-yaml` because the localization launch reads the decisions file with `yaml`. `ros2_ws/src/amr_bringup/launch/localize.launch.py:load_decisions`
5. Set the licence and maintainer. The licence is a placeholder for the founder to choose; colcon needs both fields to be non-empty. `ros2_ws/src/amr_bringup/launch/sim.launch.py:generate_launch_description`

## 4. Parameters and decisions

- `format="3"`: the current ROS manifest format.
- `version 0.1.0`: the coder's choice.
- Licence `Apache-2.0` and the maintainer email are placeholders; Karthik chooses both. The email is not a real address.

## 5. What breaks

- A dependency missing from this list: colcon still builds, but `ros2 launch` fails with "package not found" at run time, not at build time.
- A typo in a dependency name: colcon's dependency check fails the build.
- The wrong build type: CMake files are ignored and the launch folders are not installed, so `ros2 launch` cannot find them.

## 6. Diagram

```mermaid
flowchart TD
    A[package.xml] --> B[build type ament_cmake]
    A --> C[run-time deps]
    C --> D[ros_gz_sim, ros_gz_bridge, tf2_ros]
    C --> E[nav2_bringup, slam_toolbox, robot_localization]
    B --> F[CMakeLists installs folders]
```
