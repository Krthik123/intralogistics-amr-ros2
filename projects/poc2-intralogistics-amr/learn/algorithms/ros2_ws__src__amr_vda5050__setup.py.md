# Algorithm card: ros2_ws/src/amr_vda5050/setup.py

## 1. Purpose

Tells the build system (colcon with setuptools) what this package is, which Python files to install, which marker file ROS needs to find it, and which command `ros2 run` starts.

## 2. Inputs and outputs

- Input: the package folder: the `amr_vda5050` Python package, `package.xml`, and `resource/amr_vda5050` (an empty marker file).
- Output after `colcon build`: an installed package under `install/amr_vda5050`, a `vda_bridge` command that starts `ros_node.main`, and the index entry that lets `ros2 pkg list` see the package.

## 3. Algorithm

1. Read the module top to bottom; the work happens in one function, so the build can be tested by calling it. `ros2_ws/src/amr_vda5050/setup.py:package_setup`
2. Declare the package name and version (0.1.0, matching `package.xml`) and the Python packages to include, leaving out tests. `ros2_ws/src/amr_vda5050/setup.py:package_setup`
3. Install the empty marker file into the ament resource index. Without it, ROS 2 cannot find the package by name. `ros2_ws/src/amr_vda5050/setup.py:package_setup`
4. Install `package.xml` into the package's share folder, where ROS reads its dependency list. `ros2_ws/src/amr_vda5050/setup.py:package_setup`
5. Register the console entry point `vda_bridge = amr_vda5050.ros_node:main`, which is what `ros2 run amr_vda5050 vda_bridge` calls. `ros2_ws/src/amr_vda5050/setup.py:package_setup`
6. Pin paho-mqtt to 2.2.0 for pip installs. The ROS package manager may install a different version, and the MQTT callback signature changed in paho 2.x, so the pin is checked on the PC. `ros2_ws/src/amr_vda5050/setup.py:package_setup`
7. Run the function at import time, the setuptools convention. `ros2_ws/src/amr_vda5050/setup.py:package_setup`

## 4. Parameters and decisions

- Package version "0.1.0", license "Apache-2.0" (was "Proprietary" until 2026-12-06, when the POC went public), maintainer placeholder address (a reserved `.invalid` domain, not a real address).
- install_requires: paho-mqtt 2.2.0 and PyYAML, the two Python libraries the bridge imports that ROS does not provide.
- Entry point name `vda_bridge`: chosen by the coder.

## 5. What breaks

- Marker file not installed: `ros2 run amr_vda5050 vda_bridge` says the package is not found, even though the build succeeded.
- Entry point pointing at the wrong function: the node starts and does nothing; check that `main` is in `ros_node.py`.
- Version here not equal to `package.xml`: the build uses one version, the ROS index another.
- PyYAML missing: the bridge fails at start-up on `import yaml`, before it connects to the broker.
- `find_packages` picking up the test folder: the tests would be installed on the robot.

## 6. Diagram

```mermaid
flowchart TD
    A[colcon build] --> B[package_setup]
    B --> C[install amr_vda5050 Python code]
    B --> D[marker file into ament index]
    B --> E[package.xml into share]
    B --> F[vda_bridge command]
    F --> G[ros_node.main]
```
