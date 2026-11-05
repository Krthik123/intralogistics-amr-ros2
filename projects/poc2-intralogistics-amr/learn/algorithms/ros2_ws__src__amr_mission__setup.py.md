# Algorithm card: ros2_ws/src/amr_mission/setup.py

## 1. Purpose

The install script for the `amr_mission` package: it says which folders are Python code, which files are data, and which console command `mission` runs the node.

## 2. Inputs and outputs

Inputs:
- the package folders found by `find_packages`, with the test folder left out.
- the data files: the resource marker, package.xml and config/mission.yaml.

Outputs:
- an installed Python package under the install folder.
- a console command called `mission`, which runs `amr_mission.mission:main`.
- the data files copied to the share folder, where the node can find config/mission.yaml after install.

## 3. Algorithm

1. Give the package its name and version, the same as package.xml. `ros2_ws/src/amr_mission/amr_mission/mission.py:main` is the function the console command starts.
2. Find every Python package folder that has an `__init__.py`, skipping the test folder, so tests are not installed on the robot. The installed package holds the node that the install serves: `ros2_ws/src/amr_mission/amr_mission/mission.py:main`
3. Copy the resource marker into the ament index, which is how ROS 2 tools discover that the package exists. `ros2_ws/src/amr_mission/amr_mission/mission.py:main`
4. Copy package.xml and config/mission.yaml into the share folder, so the node can read them with a path that works after install. The copied config is what `ros2_ws/src/amr_mission/amr_mission/mission_logic.py:load_mission_config` reads at start.
5. Register the console command: the name `mission` maps to the `main` function in `amr_mission/mission.py`. `ros2_ws/src/amr_mission/amr_mission/mission.py:main`
6. When the robot runs `ros2 run amr_mission mission`, the generated script imports the module and passes main's return value to the exit code. `ros2_ws/src/amr_mission/amr_mission/mission.py:main`

## 4. Parameters and decisions

- `PACKAGE_NAME` `amr_mission`: must match package.xml and the folder name.
- Version 0.1.0: the coder's choice, same as package.xml.
- Excluded folder `test`: the coder's choice, so tests are not installed with the robot code.
- `install_requires`: setuptools and pyyaml, the Python packages the code imports that are not ROS packages.

## 5. What breaks

- Config file not listed in data_files: after install the node cannot find mission.yaml and exits with a file-not-found error.
- Test folder included: the test code is installed on the robot and, worse, `find_packages` may pick up a second package with the same name.
- Console entry point misspelled (for example `amr_mission.missions:main`): `ros2 run` says the executable is not found, even though the build passed.
- Resource marker name different from the package name: ROS 2 cannot find the package at all.

## 6. Diagram

```mermaid
flowchart LR
    S[setup.py] --> P[find_packages: amr_mission]
    S --> D[data files: marker, package.xml, mission.yaml]
    S --> E[console script: mission]
    E --> M[amr_mission.mission:main]
```
