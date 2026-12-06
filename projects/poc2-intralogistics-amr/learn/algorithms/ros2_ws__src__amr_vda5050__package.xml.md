# Algorithm card: ros2_ws/src/amr_vda5050/package.xml

## 1. Purpose

Declares the package to ROS 2: its name, version, build type (ament_python) and the other ROS and Python packages it needs at run time and for tests.

## 2. Inputs and outputs

- Input: read by `colcon` and `rosdep`, not by the bridge code.
- Output: the dependency list that `rosdep install` uses to install missing system packages, and the list `ros2 pkg xml` shows.

## 3. Algorithm

1. Name the package `amr_vda5050`, version 0.1.0, and the build type `ament_python` (a Python package built by setuptools). `ros2_ws/src/amr_vda5050/setup.py:package_setup`
2. List the run-time ROS packages the node imports: rclpy (the ROS Python client), geometry_msgs (poses), sensor_msgs (battery) and nav2_simple_commander (the Nav2 navigator). `ros2_ws/src/amr_vda5050/amr_vda5050/ros_node.py:main`
3. List the Python libraries the bridge imports that ROS may not provide: paho-mqtt and PyYAML. The paho key in rosdep is unverified, so the PC check resolves it. `ros2_ws/src/amr_vda5050/amr_vda5050/mqtt_link.py:MqttLink.start`
4. List the test tools: ament_copyright and ament_flake8 (the ROS linters) and pytest. `ros2_ws/src/amr_vda5050/amr_vda5050/config.py:load_bridge_config`

## 4. Parameters and decisions

- Version 0.1.0 and license "Apache-2.0", the same as the other three POC2 packages: keep equal to `setup.py`.
- The rosdep key for paho (`python3-paho-mqtt`) is not verified on Jazzy: flagged in the file itself and in PC_CHECKS.md.

## 5. What breaks

- A runtime package missing from the list: the install on the robot works, the node fails at import with "No module named ...".
- A wrong rosdep key: `rosdep install` fails before the build starts; fix the key, not the code.
- The version here not equal to `setup.py`: two versions for one package.

## 6. Diagram

```mermaid
flowchart LR
    A[package.xml] --> B[rosdep install]
    A --> C[colcon build ament_python]
    B --> D[rclpy, geometry_msgs, sensor_msgs, nav2_simple_commander]
    B --> E[paho and yaml via rosdep keys]
```
