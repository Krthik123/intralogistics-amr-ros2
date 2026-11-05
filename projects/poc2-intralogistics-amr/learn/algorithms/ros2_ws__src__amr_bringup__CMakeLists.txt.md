# Algorithm card: ros2_ws/src/amr_bringup/CMakeLists.txt

## 1. Purpose

Tell the build system which folders of the package are copied into the install area, so that the launch files, configs, world and robot model can be found by `get_package_share_directory()` at run time. A package with no Python code still needs this file to build under `ament_cmake`.

## 2. Inputs and outputs

- Input: the source folders `launch/`, `config/`, `worlds/`, `models/` next to this file.
- Output: copies of those folders under `install/amr_bringup/share/amr_bringup/` (or links to them with `--symlink-install`).
- Units: none.

## 3. Algorithm

1. Check the minimum CMake version and name the project `amr_bringup`. CMake uses the name to build the install paths. `ros2_ws/src/amr_bringup/launch/sim.launch.py:generate_launch_description` (the launch file that needs the installed folders; this file's `install(DIRECTORY ...)` call is the only work it does)
2. Find `ament_cmake`, the ROS 2 build helper that knows how to install packages and register them with the ROS index. `ros2_ws/src/amr_bringup/launch/sim.launch.py:generate_launch_description`
3. Copy the four folders into the package share directory. `install(DIRECTORY ...)` copies each folder as a whole, keeping subfolders. `ros2_ws/src/amr_bringup/launch/sim.launch.py:generate_launch_description`
4. Register the package with `ament_package()`, which writes the index entry that `ros2 launch` and `ament_index_python` read. `ros2_ws/src/amr_bringup/launch/sim.launch.py:generate_launch_description`

## 4. Parameters and decisions

- Install list: `launch config worlds models`. A folder added later must go in this list, or the launch file will not find it.
- No values; no decision lives here.

## 5. What breaks

- A folder listed here that does not exist: colcon fails the install step with "not a directory".
- A new folder not listed: the file is absent from the install and `get_package_share_directory` lookups fail at launch.
- Editing a file after `colcon build` without `--symlink-install`: the installed copy is stale. The Makefile uses symlink installs, so this is avoided.

## 6. Diagram

```mermaid
flowchart LR
    A[source folders] --> B[install DIRECTORY]
    B --> C[install/share/amr_bringup]
    C --> D[get_package_share_directory]
    D --> E[launch files load them]
```
