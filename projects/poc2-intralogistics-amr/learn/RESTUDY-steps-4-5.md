# Restudy sheet: POC2 steps 4-5 (factory world, missions, docking)

One page to reread before an explain-back. Every quote is copied from the file and line named
(paths are under `ros2_ws/src/`). Written 2026-11-29. Steps 4 and 5 are drafts: the factory world and the
docking server have not yet run live in Gazebo (`amr_bringup/worlds/factory.sdf` 2: "not run in Gazebo";
`amr_bringup/config/docking.yaml` 5: "Not yet run live").

## Step 4a: the factory world (same walls, new meaning)

A **world file** (SDF, Simulation Description Format) lists every object Gazebo simulates, with its pose and size.
The factory is the warehouse hall renamed: shelves became machines and an assembly line.

```
 world y
  +1.5   [ machine_cnc_1 ]     [ machine_cnc_2 ]     [ machine_press ]      north row (parts come out south)
  +0.45     (pad cnc_1_out)       (pad cnc_2_out)       (pad press_out)      PICK pads
   0  ───────────────────────── aisle ─────────────────────────────────
  -0.45                           (pad line_in_mid)     (pad line_in_east)  DROP pads
  -1.5   [ line_west ]         [ line_mid ]          [ line_east ]          south row (assembly line)
            x = -5                x = -1                x = +3
  charger: world (-6.5, 4.0)        robot spawn: world (0, -4)
```

- **The one rule**: the collision boxes did not move, so the old map still fits. `factory.sdf` 6-7:
  "every collision box has the same pose and size as in warehouse.sdf, so the saved map maps/warehouse.yaml
  stays valid with no new SLAM run."
- **Why new things are flat or on top**: the lidar is a rendering sensor and would see new shapes.
  `factory.sdf` 7-9: "Extra visuals stay inside the old boxes or lie flat on the floor (gpu_lidar is a rendering
  sensor, so a new visual at lidar height could show up in scans that the saved map does not have)."
  The belts: 125 "Belt on top of the segment, inside the footprint and above the lidar plane: looks only."
  The pads: 157 "Station pads: flat, no collision, below the lidar plane."
- **Machines**: 89 `<pose>-5 1.5 0.9 0 0 0</pose>`, 91 box `2.0 0.6 1.8` (2 m wide, 0.6 m deep, 1.8 m tall).
- **Charger kept**: 206-208 `charging_dock`, `<pose>-6.5 4.0 0.1 0 0 0</pose>`.

## Step 4b: stations and the world-to-map shift

A **station** is a named pose (x, y, yaw) where the robot stops to pick or drop. Nav2 goals are in the
**map frame**, so every world position is shifted.

```
 world (Gazebo) ──+ (0, 4)──► map (Nav2 goals)        pad cnc_1_out world (-5, 0.45) ─► map (-5, 4.45)
   why: SLAM started the map at the spawn point, world (0, -4)
```

- `amr_bringup/config/factory_stations.yaml` 3: "Map frame = Gazebo world frame + (0, 4): SLAM built the map
  starting at the spawn point, world (0, -4)." Line 7: `map_from_world_offset: [0.0, 4.0]`.
- **Yaw** = which way the robot faces on arrival. Line 6: "pi/2 = facing +y (north, towards the machines)."
  Picks face north (10: `cnc_1_out: {kind: pick, x: -5.0, y: 4.45, yaw: 1.5708}`), drops face south
  (13: `line_in_mid: {kind: drop, x: -1.0, y: 3.55, yaw: -1.5708}`).
- **Parts flow** (17-20): cnc_1_out -> line_in_mid, cnc_2_out -> line_in_mid, press_out -> line_in_east.
  Today only the first pair runs (15-16: "today's mission node, which knows one pick_up and one drop_off per cycle").
- **Checked without a simulator**: line 5: "tests/test_factory_stations.py checks it" (free cell on the saved map,
  room for the 0.2 m robot radius, line 8).

## Step 4c: the mission (a state machine with retries)

A **state machine** is a program that is always in one named state and moves on by fixed rules.
`amr_mission/config/mission_factory.yaml` feeds the same mission node as the warehouse:
10 `pick_up: {name: cnc_1_out, ...}`, 11 `drop_off: {name: line_in_mid, ...}`, 7 `dock_id: charger_1`, 8 `cycles: 5`.

```
 pick_up ──ok──► drop_off ──ok──► dock ──ok──► done
    │fail            │fail           │fail
    ▼                ▼               ▼
  retries left? ─yes─► RETRY same goal
       │no
       ├─ rule skip_station ─► SKIP to next goal
       └─ rule abort_and_report ─► ABORT (failed)          CANCELED ─► ABORT at once (never retried)
```

- Goal order: `amr_mission/amr_mission/mission_logic.py` 20 `GOAL_SEQUENCE: tuple[str, ...] = ("pick_up", "drop_off", "dock")`.
- Rule comes from the shared decisions file, not from code: 21 `RETRY_KEY = "p2_4_mission_retry_rule"`;
  22 `AFTER_LAST_RETRY_CHOICES = ("abort_and_report", "skip_station")`.
- The decision, `record()` 119-132: success -> 121 `return self._move_on(Action.NEXT)`; cancel -> 123
  "A cancel is an operator's decision, so it is never retried."; failure -> 126 `if self.retries_used < self.rules.max_retries:`
  -> 128 `return Action.RETRY`; then 129 `if self.rules.after_last_retry == "skip_station":` -> SKIP; else 132 `return self._fail()`.
- No ROS in this file, so it is tested in plain Python (3: "Nothing in this file imports ROS").
- The ROS side, `amr_mission/amr_mission/mission.py` 115-118: dock goals go to `self.navigator.dockRobotByID(self.config.dock_id)`,
  stations go to `self.navigator.goToPose(...)`; 131 `action = mission.record(outcome, error_code)`.

## Step 5: docking (the last few centimetres onto the charger)

**Docking** = a separate Nav2 server (`opennav_docking`) that drives the robot from a **staging pose** (a spot in
open floor in front of the dock) onto the exact **dock pose**, more precisely than normal navigation.

```
 Nav2 goToPose ─► staging pose map (-5.25, 8.0) ─► docking controller (50 Hz, odom frame) ─► dock pose map (-5.95, 8.0, yaw pi)
                  0.7 m in front of the dock                                                  within 0.05 m = docked
```

- **Where the dock pose comes from** (arithmetic in the comment, `amr_bringup/config/docking.yaml` 24-29):
  charger at world (-6.5, 4.0), 0.5 m square, east face at x -6.25; robot front is base_link + 0.25 m; 0.05 m gap:
  27 "x = -6.25 + 0.25 + 0.05 = -5.95. Yaw pi = facing west, towards the charger." 29 `pose: [-5.95, 8.0, 3.14159265]`.
- **Staging**: 33 `staging_x_offset: -0.7 # m, staging pose sits this far in front of the dock pose`;
  17 `dock_prestaging_tolerance: 0.5` (already that close = skip the navigation leg).
- **Smooth frame for the final approach**: 10 `fixed_frame: odom # docs: "recommended to be a smooth odometry frame **not** map"`
  (map can jump when AMCL corrects; odom never jumps).
- **Done when**: 32 `docking_threshold: 0.05 # m`. Timers: 12 find the dock 5 s, 14 approach 30 s.
- **Two retry layers, not one**: 15 `max_retries: 3 # the docking server's own retries; the mission's retry rule (P2-4) is separate`.
- **Sim shortcuts** (honest limits): 35 `use_external_detection_pose: false # no dock detector in the sim: trust the pose above`;
  37 `use_battery_status: false # the sim has no battery topic: "charging" = reached the pose`.
- **Measured, not assumed**: `mission.py` 85 "Distance in metres from the robot's base to the dock's map position";
  148 logs `docked, position error {error_m:.3f} m`; failures log the `error_code` (141).
- **Started by the nav launch**: `amr_bringup/launch/nav.launch.py` 6 `use_docking:=false` turns it off; the test
  `amr_tests/test_docking.py` 212 checks the docking server starts before `lifecycle_manager_navigation`, and 173
  checks the robot front clears the charger box by more than 0 and at most 0.10 m.

## Say it in one breath

The factory is the warehouse with renamed boxes, so the old map still fits; stations are world poses shifted by
(0, 4) into the map frame; the mission runs pick-up, drop-off, dock, retrying or skipping by the P2-4 rule from
decisions.yaml; the docking server takes the robot from a staging pose 0.7 m out onto the charger, on the smooth
odom frame, and the mission logs how many metres it ended from the dock.
