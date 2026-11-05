# Algorithm card: ros2_ws/src/amr_vda5050/amr_vda5050/__init__.py

## 1. Purpose

Marks the folder as the Python package `amr_vda5050` and gives one function that reports the package version.

## 2. Inputs and outputs

- Input: none.
- Output: the version as text, "0.1.0", from `package_version`. The version must match `package.xml` and `setup.py`.

## 3. Algorithm

1. Python treats a folder with an `__init__.py` file as a package, so `from amr_vda5050.bridge import VdaBridge` works in the tests and in the ROS node. The file itself runs no code at import time. `ros2_ws/src/amr_vda5050/amr_vda5050/__init__.py:package_version`
2. The version function returns the constant text "0.1.0". The ROS node prints it at start-up so a log shows which build is running. `ros2_ws/src/amr_vda5050/amr_vda5050/__init__.py:package_version`

## 4. Parameters and decisions

- Version "0.1.0": chosen by the coder; keep it equal to `package.xml` and `setup.py`.

## 5. What breaks

- The version here differs from `package.xml`: the log shows one number and the ROS package index another; nothing stops working, but a bug report can name the wrong build.
- Heavy imports added here: every import of the package, including the tests on a PC without ROS, would load them. Keep this file empty of logic.

## 6. Diagram

```mermaid
flowchart LR
    A[import amr_vda5050] --> B[__init__.py runs]
    B --> C[package_version returns 0.1.0]
    C --> D[ros_node prints version]
```
