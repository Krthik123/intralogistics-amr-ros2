# Algorithm card: ros2_ws/src/amr_vda5050/setup.cfg

## 1. Purpose

Tells setuptools to put the `vda_bridge` command in the folder where `ros2 run` looks for executables (`lib/amr_vda5050`), instead of the default `bin` folder.

## 2. Inputs and outputs

- Input: this file, read by setuptools when `colcon build` runs `setup.py`.
- Output: the installed command lands in `install/amr_vda5050/lib/amr_vda5050/`, next to the other ROS 2 executables.

## 3. Algorithm

1. setuptools reads the `[develop]` section first, so `colcon build --symlink-install` puts the command in the same folder. `ros2_ws/src/amr_vda5050/setup.py:package_setup`
2. In `[develop]`, set `script_dir` to `$base/lib/amr_vda5050`; `$base` is the install prefix that setuptools fills in. `ros2_ws/src/amr_vda5050/setup.py:package_setup`
3. Read the `[install]` section and set `install_scripts` to the same folder for a normal install. `ros2_ws/src/amr_vda5050/setup.py:package_setup`

## 4. Parameters and decisions

- The folder `lib/amr_vda5050`: the ROS 2 convention, which `ros2 run` searches. Not a choice.

## 5. What breaks

- A different folder: `ros2 run amr_vda5050 vda_bridge` reports "No executable found", even though the file is installed.
- Only `[install]` set and not `[develop]`: the symlinked development build loses the command.

## 6. Diagram

```mermaid
flowchart LR
    A[setup.cfg] --> B[install_scripts]
    B --> C[install/amr_vda5050/lib/amr_vda5050]
    C --> D[ros2 run finds vda_bridge]
```
