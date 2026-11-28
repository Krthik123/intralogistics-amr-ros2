# Algorithm card: ros2_ws/src/amr_bringup/config/docking.yaml

## 1. Purpose

Settings for the Nav2 docking server, which drives the robot onto its charger, and the list of docks it knows, with the charger's position.

## 2. Inputs and outputs

Inputs: a YAML file. `nav.launch.py` merges it into the one parameter file every Nav2 node gets (when `use_docking` is true, the default), and the docking server reads its `docking_server` block.

Outputs:
- the docking controller's timing: 50 Hz loop, 5 s to find the dock, 5 s to start charging, 30 s for the final approach.
- the dock list: `charger_1`, type simple_charging_dock, frame map, pose [-5.95 m, 8.0 m, pi rad]: the robot's base pose when docked, facing west onto the charger.
- the charging dock's tolerance: 0.05 m to count as docked, and a staging point 0.7 m in front of the charger.

## 3. Algorithm

1. The docking server reads the list of docks and their plugin names at start. `ros2_ws/src/amr_mission/amr_mission/mission_logic.py:load_dock_xy` reads the same list for the mission's error measurement. `docking_server.ros__parameters.docks`
2. The server builds a staging point: a spot 0.7 m in front of the charger, in the direction the robot must come in from. `ros2_ws/src/amr_mission/amr_mission/mission.py:MissionRunner._send` sends the dock request by name, which uses this point. `staging_x_offset`
3. The robot drives to the staging point with Nav2, then the final approach runs under the docking controller at 50 Hz until the robot is within the docking threshold of the charger. `ros2_ws/src/amr_mission/amr_mission/mission.py:wait_for_outcome` waits for that result.
4. When the robot stops inside the threshold, the server waits up to wait_charge_timeout for charging to start. A timeout is a docking failure with a code from DockRobot (906 for failed to charge). `ros2_ws/src/amr_mission/amr_mission/mission.py:MissionRunner._log_dock` logs it.
5. The mission reads the charger's x and y from this file and compares the robot's real position with it, so the logged position error uses the same point the docking server aims for. `ros2_ws/src/amr_mission/amr_mission/mission_logic.py:load_dock_xy`

## 4. Parameters and decisions

- `controller_frequency` 50.0 Hz: coder's choice; fast enough for a smooth final approach on a small robot.
- `initial_perception_timeout` 5.0 s, `wait_charge_timeout` 5.0 s, `dock_approach_timeout` 30.0 s: coder's placeholders. Tune on the PC.
- `max_retries` 3: the docking server's own retries. Separate from the mission's retry rule (decision P2-4), which decides what the mission does after the server gives up.
- `docking_threshold` 0.05 m and `staging_x_offset` -0.7 m: coder's placeholders; the threshold decides how precise "docked" is.
- `pose` of charger_1: [-5.95, 8.0, 3.14159265], worked out on 2026-11-29 from the world, not measured in the sim. The charger block in `warehouse.sdf` (and `factory.sdf`) is at world (-6.5, 4.0), 0.5 m square, so its east face is at world x -6.25. Map = world + (0, 4). The robot body reaches 0.25 m ahead of base_link, and a 0.05 m gap is left: x = -6.25 + 0.25 + 0.05 = -5.95. Yaw pi means the robot faces west. The staging point is 0.7 m behind: map (-5.25, 8.0), in open floor. `test_docking.py` checks all of this.
- `use_external_detection_pose: false`: no dock detector runs in the sim, so the server trusts the pose above (Nav2 docs: "Whether to use external detection topic for dock or use the databases' pose", default false).
- `use_battery_status: false`: the sim has no battery topic, so "charging" means only "reached the pose".
- The charger block is 0.2 m tall and the lidar sits about 0.275 m above the floor, so the lidar does not see the charger: it is not on the saved map or in the costmaps. The docking controller ignores collisions within 0.3 m of the dock pose anyway (`dock_collision_threshold`, docs default).
- Plugin names (`simple_charging_dock`, `opennav_docking::SimpleChargingDock`) and every key: checked on 2026-11-29 against Nav2's own example inside the image (`nav2_bringup/params/nav2_params.yaml`, the `docking_server` block) and the Nav2 docs page "Docking Server". Not yet run live.

## 5. What breaks

- Charger pose wrong by 0.3 m: the robot drives to the wrong spot and the approach ends in a timeout (906) or a stall; the logged position error shows the gap.
- docking_threshold too tight (say 0.001 m): the robot hunts back and forth at the charger and never counts as docked.
- docking_threshold too loose: the robot is "docked" but its contacts miss the charger, so it does not charge.
- staging_x_offset too small (robot starts too close): there is no room for the final approach and the robot bumps the charger.
- wait_charge_timeout too short: the robot leaves before the charger has time to start, which looks like a failure but was a timing problem.
- Key name typed wrong: the server may ignore the unknown key and use the default without an error, so watch its start-up log on the PC. `test_docking.py` catches only a missing required key (`dock_plugins`, `docks`).
- Charger moved in the world but not here: the robot docks against empty air or drives its front into the block. The mission's logged position error does not show this, because it measures against this same file (lab 5.1).

## 6. Diagram

```mermaid
flowchart LR
    F[docking.yaml] --> S[dock list: charger_1]
    S --> ST[staging point 0.7 m out]
    ST --> N[Nav2 drives to staging]
    N --> A[final approach at 50 Hz]
    A --> C{within 0.05 m?}
    C -->|yes| CH[charging starts]
    C -->|no or timeout| E[error code 90x]
```
