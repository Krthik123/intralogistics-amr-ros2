# Step 5 break-it labs: docking

**Written 2026-11-29, NOT RUN. Updated in round 4 (same night):** `nav.launch.py` now starts the docking server itself (`use_docking`, default true), so the T3 Nav2 line of [README.md](README.md) brings it up with the rest of Nav2, and these labs break it through T3's launch arguments. Start the stack first (T1 simulator, T2 localization, T3 Nav2). Every command uses `$RUN`, which carries `ROS_DOMAIN_ID` and `GZ_PARTITION`.

Words. **Docking server** = the Nav2 node (`opennav_docking`) that drives the robot from a staging pose onto the charger. **Staging pose** = a point in front of the dock where the final slow approach starts. **Dock database** = the dock poses the server believes; here the `docks:` list in `docking.yaml`. **Lifecycle node** = a ROS 2 node that starts "unconfigured" and must be told `configure`, then `activate`, before it works.

**Charger pose.** `docking.yaml` now holds the real charger: dock pose map (-5.95, 8.0, yaw pi), worked out from the world (the charger block at world (-6.5, 4.0) = map (-6.5, 8.0), its east face at x -6.25, the robot's front 0.25 m ahead of base_link, a 0.05 m gap). The staging pose is map (-5.25, 8.0). Worked out, not yet driven in the sim.

## The docking server (part of T3)

The normal T3 line starts it: `nav.launch.py` adds `docking_server` (package `opennav_docking`) to the node list and to `lifecycle_manager_navigation`'s `node_names`, so it is configured and activated with Nav2. The image has it: `/opt/ros/jazzy/lib/opennav_docking/opennav_docking` (navigation2 1.3.13, checked 2026-11-29). Check it is up after T3:

```bash
$RUN "$ROS && ros2 lifecycle get /docking_server && ros2 action list | grep dock_robot"
```

Expected: `active [3]` and `/dock_robot`.

---

## Lab 5.1 Dock target moved 0.5 m

The docking server gets a **copy** of `docking.yaml` with the dock moved 0.5 m backwards along its own x axis (away from the charger, towards the staging side). The mission still measures its error against the **original** file.

**Break (T3, instead of the normal Nav2 line):**

```bash
$RUN "$ROS && python3 -c \"import math, yaml; d = yaml.safe_load(open('src/amr_bringup/config/docking.yaml')); p = d['docking_server']['ros__parameters']['charger_1']['pose']; p[0] -= 0.5 * math.cos(p[2]); p[1] -= 0.5 * math.sin(p[2]); yaml.safe_dump(d, open('/tmp/lab_docking.yaml', 'w')); print('moved dock pose', p)\" && ros2 launch amr_bringup nav.launch.py docking_params_file:=/tmp/lab_docking.yaml"
```

The dock faces west (yaw pi), so "0.5 m backwards along its x axis" moves it east: x -5.95 becomes -5.45.

Then the mission (T4), one cycle, error measured against the real file:

```bash
$RUN "$ROS && python3 -c \"import yaml; d = yaml.safe_load(open('src/amr_mission/config/mission.yaml')); d['cycles'] = 1; yaml.safe_dump(d, open('/tmp/lab_mission.yaml', 'w'))\" && ros2 run amr_mission mission --ros-args -p mission_config:=/tmp/lab_mission.yaml -p docking_config:=/ros2_ws/src/amr_bringup/config/docking.yaml -p decisions_file:=/contracts/decisions.yaml"
```

**What you will see (expected):** the robot stops about 0.5 m short of the yellow charger block (its front about 0.55 m from the block instead of 0.05 m) and the docking server reports **success**. It has no way to know: with `use_external_detection_pose` left at its default `false` it trusts its own database pose, and with `use_battery_status: false` "charging" means only "reached the pose". The mission log shows the truth:

```
cycle 1: dock attempt 1 -> succeeded, action next
cycle 1: docked, position error 0.50x m
```

Repeat with the mission's `docking_config:=/tmp/lab_docking.yaml` (it must run in the same container as the copy, so put the copy step, the T3 launch in the background and the mission in one `$RUN` line): now the error reads about 0.00 m although the robot is still 0.5 m from the charger. **The error is only as true as the pose it is measured against.**

**Restore:** Ctrl-C in T3 and start the normal T3 line again (it reads the real `docking.yaml`).

**Lines that explain it:**

`ros2_ws/src/amr_bringup/config/docking.yaml` lines 20-22, 29 and 30-37:

```yaml
    charger_1:
      type: "simple_charging_dock"
      frame: map
      ...
      pose: [-5.95, 8.0, 3.14159265]
    simple_charging_dock:
      plugin: "opennav_docking::SimpleChargingDock"
      docking_threshold: 0.05 # m, how close the robot must be to the dock pose to count as docked
      staging_x_offset: -0.7 # m, staging pose sits this far in front of the dock pose
      staging_yaw_offset: 0.0 # rad
      use_external_detection_pose: false # no dock detector in the sim: trust the pose above (docs default)
      use_stall_detection: false
      use_battery_status: false # the sim has no battery topic: "charging" = reached the pose
```

The dock (`charger_1`) gives only its type, frame and pose; the behaviour settings sit under the plugin name `simple_charging_dock`, the way Nav2's own example lays them out (`nav2_bringup/params/nav2_params.yaml`, `docking_server` block).

`ros2_ws/src/amr_mission/amr_mission/mission.py` lines 85-92 (`measure_dock_error`): the robot's `map -> base_link` position from TF, then `pose_error_m(position.x, position.y, dock_xy[0], dock_xy[1])`, where `dock_xy` came from the `docking_config` file the mission was given (line 165: `dock_xy = load_dock_xy(docking_path, config.dock_id)`).

Nav2 docs, Docking Server: `<dock_name>.use_external_detection_pose`: "Default: `false`. Whether to use external detection topic for dock or use the databases' pose." `<dock_name>.docking_threshold`: "Default: `0.05`. If not using stall detection, the pose threshold to the docking pose where `isDocked() = true`." `<dock_name>.use_battery_status`: "Default: `true`. Whether to use the battery state message or `isDocked()` for `isCharging()`." `<dock_name>.staging_x_offset`: "Default: `-0.7`. Staging pose offset forward (negative) of dock pose (m)." (source: `core_servers/configuring_docking_server.md`)

---

## Lab 5.2 The docking server is not running

Until round 4 this was the state of the repo: no launch file started `opennav_docking`. Now the switch `use_docking:=false` brings that state back on purpose.

**Break (T3, instead of the normal Nav2 line):**

```bash
$RUN "$ROS && ros2 launch amr_bringup nav.launch.py use_docking:=false"
```

Then the mission (T4 line from lab 5.1).

**What you will see (expected):** Nav2 goes active as usual (the lifecycle manager does not wait for the docking server, because with docking off it is not in its list either). Pick-up and drop-off succeed, then the mission prints `"DockRobot" action server not available, waiting...` once a second, forever. Nothing fails, nothing times out, no report is printed: the run just hangs at the dock step.

**Restore:** Ctrl-C in T3 and start the normal T3 line. The waiting mission continues on its own once `/dock_robot` appears.

**Lines that explain it:**

`ros2_ws/src/amr_mission/amr_mission/mission.py` lines 115-116: `if goal == "dock":` / `return self.navigator.dockRobotByID(self.config.dock_id)`.

`nav2_simple_commander/robot_navigator.py` in the image (`/opt/ros/jazzy/lib/python3.12/site-packages/`), line 101 (the client's action name) and lines 410-412 (the wait):

```python
        self.docking_client = ActionClient(self, DockRobot, 'dock_robot')
```

```python
        self.info("Waiting for 'DockRobot' action server")
        while not self.docking_client.wait_for_server(timeout_sec=1.0):
            self.info('"DockRobot" action server not available, waiting...')
```

`ros2_ws/src/amr_bringup/launch/nav_layout.py` line 46 and lines 97-104 (the node and its lifecycle entry are added together, or not at all; any entry a custom params file already carries is removed first):

```python
DOCKING_NODE = NodeSpec("opennav_docking", "opennav_docking", "docking_server")
```

```python
    names = [name for name in manager["node_names"] if name != DOCKING_NODE.name]
    merged.pop(DOCKING_SECTION, None)
    if docking is not None:
        if DOCKING_SECTION not in docking:
            raise ValueError(f"docking parameters have no top-level {DOCKING_SECTION!r} block")
        merged[DOCKING_SECTION] = copy.deepcopy(docking[DOCKING_SECTION])
        names.append(DOCKING_NODE.name)
    manager["node_names"] = names
```

`ros2_ws/src/amr_bringup/launch/nav.launch.py` line 85: `for spec in node_specs(use_docking)`: with `use_docking:=false` the docking server is simply not in the list.

Server side, Nav2 source `nav2_docking/opennav_docking/src/docking_server.cpp` (jazzy branch), lines 75-76: `docking_action_server_ = std::make_unique<DockingActionServer>(` / `node, "dock_robot",`. Same name, no namespace on either side, so both meet at `/dock_robot`.

Nav2 docs, Docking Server: "`dock_plugins` and either `docks` or `dock_database` are required." (source: `configuring_docking_server.md`, docs.nav2.org repository)
