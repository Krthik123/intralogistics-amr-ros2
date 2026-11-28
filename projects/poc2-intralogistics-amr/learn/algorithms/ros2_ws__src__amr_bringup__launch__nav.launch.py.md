# Algorithm card: ros2_ws/src/amr_bringup/launch/nav.launch.py

## 1. Purpose

Start the AMR's navigation stack as separate ROS 2 nodes (planner, controller, costmaps, safety, filters, docking server, lifecycle managers), each given one merged parameter file that already contains the decision-based safety zones and, by default, the charger.

## 2. Inputs and outputs

- Launch arguments: use_sim_time (true or false), params_file (path to nav2_params.yaml), collision_params_file (path to collision_monitor.yaml), use_docking (true by default), docking_params_file (path to docking.yaml).
- Reads: those YAML files, decisions.yaml (through zone_geometry.py), and the mask YAML files in the installed maps folder (paths only).
- Output: one temporary YAML file holding every node's parameters, and 13 ROS 2 nodes started in order (12 with use_docking:=false). Robot-side topics: the controller and the behaviour server (recoveries) publish cmd_vel_nav, the smoother publishes cmd_vel_smoothed, the Collision Monitor publishes cmd_vel (speeds in m/s and rad/s). The docking server publishes cmd_vel directly during the final approach, as in Nav2's own launch file.

## 3. Algorithm

1. Declare the five launch arguments with their defaults, then run the setup function once the values are known (the paths can only be resolved at that point). `ros2_ws/src/amr_bringup/launch/nav.launch.py:generate_launch_description`
2. Read use_sim_time and use_docking as true or false flags (true/1/yes/on or false/0/no/off); any other word stops the launch instead of quietly meaning false. `ros2_ws/src/amr_bringup/launch/nav.launch.py:is_true`, `ros2_ws/src/amr_bringup/launch/nav_layout.py:parse_bool`
3. Resolve the file paths and the maps folder from the installed package. The docking file path is used only when use_docking is true. `ros2_ws/src/amr_bringup/launch/nav.launch.py:launch_setup`
4. Read each YAML file into a dictionary. `ros2_ws/src/amr_bringup/launch/nav.launch.py:load_yaml`
5. Merge them into one dictionary through nav_layout.py: nav2_params, the Collision Monitor block with zone points from decisions.yaml, the mask paths, and (with docking) the docking_server block plus its name in lifecycle_manager_navigation's node list. Write the result to a temporary file. `ros2_ws/src/amr_bringup/launch/nav.launch.py:merged_parameter_file`
6. Turn each entry of the node list from nav_layout.py into a Node with the merged file and use_sim_time. A node reads only the section named after itself, so one file serves all of them, as Nav2 does. `ros2_ws/src/amr_bringup/launch/nav_layout.py:node_specs`

## 4. Parameters and decisions

- use_sim_time: true by default, because the Gazebo simulator publishes /clock. Coder default.
- params_file and collision_params_file: the two config files in amr_bringup/config. Coder choice (2026-11-05).
- use_docking: true by default (round 4, 2026-11-29). Without a docking server the mission waits forever at its dock step (lab 5.2). `use_docking:=false` is for runs that never dock.
- docking_params_file: amr_bringup/config/docking.yaml by default.
- The zone distances and shape do not appear here; they come from decisions.yaml through zone_geometry.py (Karthik's P2-3 decision).
- Node names are fixed by nav2_params.yaml and docking.yaml. Renaming a node without renaming its section leaves that node with no settings.

## 5. What breaks

- use_sim_time false while the simulator runs: the nodes read the wall clock, the transforms look too old, and the costmaps and Collision Monitor drop their data.
- A node name that does not match its section: that node starts with default settings, and the behaviour looks like "the planner ignores the map".
- use_docking:=false but the mission still runs its dock step: it prints "DockRobot action server not available, waiting..." forever.
- docking_server listed by the lifecycle manager but not started (for example, the node list and the merge disagree): the manager waits for it and navigation never goes active. nav_layout.py adds both or neither, and test_docking.py checks it.
- The temporary file cannot be written (full disk): the launch stops before any node starts; no node runs with missing settings.

## 6. Diagram

```mermaid
flowchart LR
    A[launch args] --> B[launch_setup]
    B --> C[merged_parameter_file]
    C --> L[nav_layout merge]
    B --> S[nav_layout node_specs]
    S --> N[Nav2 nodes]
    S --> D{use_docking?}
    D -->|true| K[docking_server]
    L --> N
    L --> K
    N --> M[lifecycle managers activate]
    K --> M
```
