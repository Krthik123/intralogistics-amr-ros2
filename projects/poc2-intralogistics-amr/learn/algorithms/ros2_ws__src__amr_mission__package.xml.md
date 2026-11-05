# Algorithm card: ros2_ws/src/amr_mission/package.xml

## 1. Purpose

The package manifest: it tells the ROS 2 build tool (colcon) what the `amr_mission` package is, which other packages it needs at run time, and that it is a plain Python package.

## 2. Inputs and outputs

Inputs: none at run time. colcon reads the file while building.

Outputs:
- the package name `amr_mission`, version 0.1.0, licence Apache-2.0.
- the run-time dependencies: rclpy, geometry_msgs, nav2_simple_commander, tf2_ros and python3-yaml.
- the build type `ament_python`, which tells colcon to use setup.py.

## 3. Algorithm

1. colcon finds the package by reading this file's name field, which must match the folder name and the package name in setup.py. `ros2_ws/src/amr_mission/amr_mission/mission.py:main` is the code the package ends up running.
2. colcon reads each exec_depend and makes sure it is installed before building; a missing one stops the build with a rosdep message. `ros2_ws/src/amr_mission/amr_mission/mission.py:main` imports these at run time (rclpy, nav2_simple_commander, tf2_ros).
3. colcon reads the build type `ament_python` and runs setup.py to install the code and the console script. `ros2_ws/src/amr_mission/amr_mission/mission.py:main`
4. The XML schema line lets an editor check the file; it does nothing at build time. `ros2_ws/src/amr_mission/amr_mission/mission.py:main`

## 4. Parameters and decisions

- name `amr_mission`, version `0.1.0`: the coder's choice; must match setup.py.
- licence Apache-2.0: the coder's choice to match the Nav2 packages it uses.
- maintainer email: the founder's address, as the package maintainer. This is not a secret; it is the contact field ROS tools expect.
- python3-yaml: the Ubuntu name for PyYAML; the rosdep key that installs it.

## 5. What breaks

- Name different from the folder or setup.py: colcon builds the package under one name and installs it under another, so `ros2 run amr_mission mission` cannot find it.
- Dependency missing (for example nav2_simple_commander): the build can succeed, then the node fails at start with an import error, so the gate must run the node, not only the build.
- python3-yaml missing from the image: the node cannot read the config files and exits at its first step.
- build_type changed to cmake: colcon ignores setup.py and the console script is never installed.

## 6. Diagram

```mermaid
flowchart TD
    X[package.xml] --> N[name and version]
    X --> D[exec_depend list]
    X --> B[build type ament_python]
    D --> R[rclpy, nav2_simple_commander, tf2_ros, python3-yaml]
    B --> S[setup.py installs code and console script]
```
