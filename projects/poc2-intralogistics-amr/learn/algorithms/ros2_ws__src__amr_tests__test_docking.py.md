# Algorithm card: ros2_ws/src/amr_tests/test_docking.py

## 1. Purpose

Prove, without a simulator and without starting any ROS node, that the docking server is set up so the mission's dock step can finish: the file is complete, the charger pose matches the world, the launch file starts and activates the server, and the mission calls it by the right name.

## 2. Inputs and outputs

- Inputs: docking.yaml, nav2_params.yaml, collision_monitor.yaml, the saved map (warehouse.yaml + warehouse.pgm), warehouse.sdf and factory.sdf (charger box), model.sdf (robot length), the mission YAML files, mission.py, and inside the POC2 image the installed nav2_simple_commander and nav.launch.py.
- Output: 18 pass or fail results. On the PC 16 run and 2 skip (they need ROS); inside the image all 18 run.

## 3. Algorithm

1. Read the docking parameters and the charger pose. `ros2_ws/src/amr_tests/test_docking.py:dock_pose`
2. Check the required keys (dock_plugins and docks), that charger_1's type is a loaded plugin, its frame is map, and detection and battery use are off. `ros2_ws/src/amr_tests/test_docking.py:test_charger_type_is_a_loaded_plugin_with_a_map_pose`
3. Read the charger's collision box from each world and the robot's front from model.sdf; check that the docked robot faces west and its front sits 0 to 0.10 m from the charger's east face, on the charger's centre line. `ros2_ws/src/amr_tests/test_docking.py:test_robot_front_just_clears_the_charger_box`
4. Read the saved map the way map_server does (trinary, negate 0). `ros2_ws/src/amr_tests/test_docking.py:read_saved_map`
5. Check the dock pose's cell is free and any occupied cell under the robot lies within 0.3 m of the dock pose, where the docking controller ignores collisions. `ros2_ws/src/amr_tests/test_docking.py:test_dock_pose_cell_is_free_and_any_hit_is_inside_the_collision_ignore_zone`
6. Compute the staging point (0.7 m behind along the dock's x axis) and check it has no occupied cell within 0.5 m. `ros2_ws/src/amr_tests/test_docking.py:test_staging_pose_is_in_open_floor`
7. Check the launch layout: with docking, the server starts once, before the lifecycle managers, and is last in the navigation manager's list; without docking, both are absent; the inputs stay unchanged; a params_file that already lists the server is cleaned either way. `ros2_ws/src/amr_tests/test_docking.py:test_a_params_file_that_already_lists_the_server_is_cleaned`
8. Check every mission file's dock_id is a listed dock, mission.py calls dockRobotByID, and (in the image) the commander's client uses the action name 'dock_robot', the name the server creates. `ros2_ws/src/amr_tests/test_docking.py:test_simple_commander_action_name_matches_the_server`
9. In the image only: load nav.launch.py, build its launch description, and run its setup with use_docking true and false: 13 and 12 Node objects, with opennav_docking present only in the first. Building Node objects starts nothing. `ros2_ws/src/amr_tests/test_docking.py:test_launch_file_builds_and_starts_the_docking_server`

## 4. Parameters and decisions

- Map = world + (0, 4): SLAM started at the spawn point world (0, -4) (learn/labs/README.md).
- Gap 0 to 0.10 m between the robot's front and the charger: the pose leaves 0.05 m, so a small error in either direction still passes, a wrong side or a wrong axis does not.
- 0.3 m collision-ignore zone: Nav2 docs default for `controller.dock_collision_threshold`; docking.yaml does not change it.
- Staging point clearance: robot radius 0.2 m + 0.3 m margin, occupied cells only. Single unknown cells are SLAM speckle here, which Nav2's planner may cross.
- Server action name 'dock_robot': `opennav_docking/src/docking_server.cpp` (Jazzy branch) line 76. The compiled library does not hold the name as readable text, so the source file was read.
- The launch test needs `POC_DECISIONS`, as in CI's colcon job, because decisions.yaml lies outside the mounted workspace.

## 5. What breaks

- Charger moved in a world file: test 3 fails for that world and names the gap.
- Dock pose given in world coordinates (y 4.0 instead of 8.0): test 3 fails on the centre line.
- Someone adds docking_server to nav2_params.yaml's node_names by hand, or passes a params_file saved from a docking launch: the merge strips it, and the "already lists the server" tests check off drops it and on lists it once. If that cleaning were removed, use_docking:=false would hang the manager.
- A Nav2 upgrade renames the action: the image test fails on the 'dock_robot' line.
- On a PC without ROS the last two tests skip, so a broken launch file only shows in the image or in CI's colcon job.

## 6. Diagram

```mermaid
flowchart LR
    Y[docking.yaml] --> K[keys and plugin]
    Y --> P[dock pose]
    W[world charger box] --> G[front gap 0 to 0.10 m]
    P --> G
    P --> M[saved map: dock and staging]
    L[nav_layout] --> S[start and activate]
    MI[mission files] --> A[dock_robot name]
    IMG[POC2 image] --> LB[launch builds]
```
