# Algorithm card: ros2_ws/src/amr_bringup/launch/nav_layout.py

## 1. Purpose

Decide which navigation nodes `nav.launch.py` starts and build the one parameter set they all share, in plain Python, so tests can check it on any PC without ROS. It is also where the docking server is switched on or off.

## 2. Inputs and outputs

- Inputs: `use_docking` (true or false); the dictionaries read from nav2_params.yaml, collision_monitor.yaml and (optionally) docking.yaml; the zone point strings from zone_geometry.py; the maps folder path.
- Outputs: an ordered list of node descriptions (package, program, node name, topic renames); one merged parameter dictionary. The input dictionaries are not changed.

## 3. Algorithm

0. Read a launch switch as true or false; a word that is neither (a typo) raises an error, so a misspelt use_docking cannot start Nav2 without the docking server unnoticed. `ros2_ws/src/amr_bringup/launch/nav_layout.py:parse_bool`
1. List the nodes in start order: the ten Nav2 nodes, then the docking server if use_docking is true, then the two lifecycle managers last, because a manager must find every node it lists. `ros2_ws/src/amr_bringup/launch/nav_layout.py:node_specs`
2. Copy nav2_params, add the Collision Monitor block, and write the PolygonSlow and PolygonStop zone points into it. `ros2_ws/src/amr_bringup/launch/nav_layout.py:merge_parameters`
3. Point the keepout and speed map servers at the mask files in the maps folder. `ros2_ws/src/amr_bringup/launch/nav_layout.py:merge_parameters`
4. First remove any `docking_server` block and node_names entry the inputs already carry (a custom params_file saved from a docking launch). Then, with docking: refuse a file with no `docking_server` block; copy that block in; list `docking_server` once, last, in lifecycle_manager_navigation's node_names. Without docking, neither is there, so the manager never waits for a node that is not started (both or neither). `ros2_ws/src/amr_bringup/launch/nav_layout.py:merge_parameters`

## 4. Parameters and decisions

- Docking server: package and program `opennav_docking`, node name `docking_server`, the same as Nav2 Jazzy's own `navigation_launch.py` (read inside the image on 2026-11-29). Nav2's file gives it no cmd_vel rename, so here it has none either: during the final approach its commands go straight to the robot, not through the smoother or the Collision Monitor. Its own controller checks the local costmap for collisions instead (`controller.use_collision_detection`, docs default true).
- The controller's and the behaviour server's cmd_vel are renamed to cmd_vel_nav, so their commands (path following, and the spin / back-up recoveries) pass the velocity smoother and the Collision Monitor (nav2_params.yaml, collision_monitor.yaml), as in Nav2's own navigation_launch.py. The behaviour server's remap was added in the night review (2026-11-29). Only the docking server publishes cmd_vel directly.
- nav2_params.yaml itself never lists docking_server. The name is added here, only when the node really starts.
- Plain Python with no ROS imports, so test_docking.py runs on the PC and in CI's plain job.

## 5. What breaks

- The docking server added to the node list but not to the manager's node_names: it stays unconfigured, and every dock request fails.
- The opposite (listed but not started): lifecycle_manager_navigation waits for it and the whole of navigation never goes active.
- A docking file without the `docking_server` block: refused with an error naming the block, before any node starts.
- Changing the merge to edit the input dictionaries in place: a second launch in the same process would list docking_server twice. The copy prevents it, and a test checks the inputs stay unchanged.

## 6. Diagram

```mermaid
flowchart LR
    U[use_docking] --> NS[node_specs]
    NS --> NAV[10 Nav2 nodes]
    NS -->|true| DK[docking_server]
    NS --> LM[2 lifecycle managers last]
    F[nav2 + collision + zones] --> MP[merge_parameters]
    D[docking.yaml] -->|if docking| MP
    MP --> P[one parameter dict]
    MP -->|adds name| LM
```
