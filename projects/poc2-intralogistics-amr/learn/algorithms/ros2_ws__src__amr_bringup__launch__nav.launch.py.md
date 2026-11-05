# Algorithm card: ros2_ws/src/amr_bringup/launch/nav.launch.py

## 1. Purpose

Start the AMR's navigation stack as separate ROS 2 nodes (planner, controller, costmaps, safety, filters, lifecycle managers), each given one merged parameter file that already contains the decision-based safety zones.

## 2. Inputs and outputs

- Launch arguments: use_sim_time (true or false), params_file (path to nav2_params.yaml), collision_params_file (path to collision_monitor.yaml).
- Reads: those two YAML files, decisions.yaml (through zone_geometry.py), and the mask YAML files in the installed maps folder (paths only).
- Output: one temporary YAML file holding every node's parameters, and a list of about 12 ROS 2 nodes started in order. Robot-side topics: the controller publishes cmd_vel_nav, the smoother publishes cmd_vel_smoothed, the Collision Monitor publishes cmd_vel (speeds in m/s and rad/s).

## 3. Algorithm

1. Declare the three launch arguments with their defaults, then run the setup function once the values are known (the paths can only be resolved at that point). `ros2_ws/src/amr_bringup/launch/nav.launch.py:generate_launch_description`
2. Read the first argument as a true or false flag, and resolve the two file paths and the maps folder from the installed package. `ros2_ws/src/amr_bringup/launch/nav.launch.py:launch_setup`
3. Read one YAML file into a dictionary. `ros2_ws/src/amr_bringup/launch/nav.launch.py:load_yaml`
4. Merge the files into one dictionary: start from nav2_params.yaml, add the collision_monitor section, then write the two zone point strings into the PolygonSlow and PolygonStop blocks, computed from decisions.yaml. Point the two map servers at the full paths of the mask YAML files. Write the result to a new temporary file and return its path. `ros2_ws/src/amr_bringup/launch/nav.launch.py:merged_parameter_file`
5. Create each node with the same merged file, plus use_sim_time. A node reads only the section named after itself, so one file serves all of them, as Nav2 does. The controller's cmd_vel output is renamed to cmd_vel_nav. `ros2_ws/src/amr_bringup/launch/nav.launch.py:launch_setup`
6. Start the nodes in dependency order: the behaviour tree navigator, planner, controller, behaviour server, velocity smoother, Collision Monitor, then the keepout and speed map servers and their info servers, then the two lifecycle managers. A lifecycle manager is the node that moves each group from configured to active. `ros2_ws/src/amr_bringup/launch/nav.launch.py:launch_setup`

## 4. Parameters and decisions

- use_sim_time: true by default, because the Gazebo simulator publishes /clock. Coder default.
- params_file and collision_params_file: the two config files in amr_bringup/config. Coder choice (2026-11-05).
- The zone distances and shape do not appear here; they come from decisions.yaml through zone_geometry.py (Karthik's P2-3 decision).
- Node names are fixed by nav2_params.yaml. Renaming a node here without renaming its section there leaves that node with no settings.

## 5. What breaks

- use_sim_time false while the simulator runs: the nodes read the wall clock, the transforms look too old, and the costmaps and Collision Monitor drop their data.
- A node name that does not match its section: that node starts with default settings, and the behaviour looks like "the planner ignores the map".
- cmd_vel not renamed: the controller's commands bypass the smoother and the Collision Monitor, so the stop zone does nothing.
- Lifecycle managers started before a node they list: that node stays unconfigured and navigation never goes active.
- The temporary file cannot be written (full disk): the launch stops before any node starts; no node runs with missing settings.

## 6. Diagram

```mermaid
flowchart TD
    A[launch args] --> B[launch_setup]
    B --> C[merged_parameter_file]
    C --> D[planner and controller]
    C --> E[behaviour server and smoother]
    E --> F[Collision Monitor]
    C --> G[keepout and speed map servers]
    G --> H[filter info servers]
    D --> I[lifecycle managers activate]
    F --> I
    H --> I
```
