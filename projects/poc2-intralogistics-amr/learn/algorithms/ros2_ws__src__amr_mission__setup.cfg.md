# Algorithm card: ros2_ws/src/amr_mission/setup.cfg

## 1. Purpose

Tells the build where to put the console command `mission`, so `ros2 run amr_mission mission` can find it in the install folder.

## 2. Inputs and outputs

Inputs: the build's install and develop settings, read by setuptools when setup.py runs.

Outputs:
- for `colcon build --symlink-install` (the develop section): the command is placed in the package's lib folder as a link back to the source.
- for a normal install (the install section): the command is copied to the package's lib folder.

## 3. Algorithm

1. In the develop section, set the script folder to `lib/amr_mission` under the install base, so the develop build puts the command where ROS 2 looks. `ros2_ws/src/amr_mission/amr_mission/mission.py:main` is the command this places.
2. In the install section, set the same folder for the normal install, so both build modes agree. `ros2_ws/src/amr_mission/amr_mission/mission.py:main`
3. The `$base` text is filled in by the build tool with the install path at build time; this file itself runs no code. `ros2_ws/src/amr_mission/amr_mission/mission.py:main`

## 4. Parameters and decisions

- The folder `lib/amr_mission` is fixed by the ament convention for Python packages. Not a decision.
- Both sections use the same folder so develop and install builds match.

## 5. What breaks

- Folder path different from `lib/amr_mission`: the command is installed where `ros2 run` does not look, and the run fails with "executable not found".
- Only one section set: the symlinked develop build works but the real install does not, so the robot would only work from the source tree.

## 6. Diagram

```mermaid
flowchart LR
    C[setup.cfg] --> DV[develop: script_dir]
    C --> IN[install: install_scripts]
    DV --> L[lib/amr_mission]
    IN --> L
    L --> R[ros2 run amr_mission mission]
```
