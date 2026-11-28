# Step 5 break-it labs: docking

**Written 2026-11-29, NOT RUN.** Start the stack first: [README.md](README.md) (T1 simulator, T2 localization, T3 the normal Nav2 line). Every command uses `$RUN`, which carries `ROS_DOMAIN_ID` and `GZ_PARTITION`.

Words. **Docking server** = the Nav2 node (`opennav_docking`) that drives the robot from a staging pose onto the charger. **Staging pose** = a point in front of the dock where the final slow approach starts. **Dock database** = the dock poses the server believes; here the `docks:` list in `docking.yaml`. **Lifecycle node** = a ROS 2 node that starts "unconfigured" and must be told `configure`, then `activate`, before it works.

**Before these labs:** `docking.yaml` must hold the real charger pose (today it is the placeholder `[6.0, 0.0, 0.0]`; the charger block in the world is at world (-6.5, 4.0) = map (-6.5, 8.0)). Flow 1 sets it in step 5.

## Start the docking server (T5)

No launch file in POC2 starts it yet (see lab 5.2). The image has it: `/opt/ros/jazzy/lib/opennav_docking/opennav_docking` (checked in `robo-poc2-amr:jazzy`, navigation2 1.3.13, on 2026-11-29).

```bash
$RUN "$ROS && (ros2 run opennav_docking opennav_docking --ros-args --params-file src/amr_bringup/config/docking.yaml -p use_sim_time:=true &) && sleep 5 && ros2 lifecycle set /docking_server configure && ros2 lifecycle set /docking_server activate && wait"
```

---

## Lab 5.1 Dock target moved 0.5 m

The docking server gets a **copy** of `docking.yaml` with the dock moved 0.5 m backwards along its own x axis (away from the charger, towards the staging side). The mission still measures its error against the **original** file.

**Break (T5, instead of the line above):**

```bash
$RUN "$ROS && python3 -c \"import math, yaml; d = yaml.safe_load(open('src/amr_bringup/config/docking.yaml')); p = d['docking_server']['ros__parameters']['charger_1']['pose']; p[0] -= 0.5 * math.cos(p[2]); p[1] -= 0.5 * math.sin(p[2]); yaml.safe_dump(d, open('/tmp/lab_docking.yaml', 'w')); print('moved dock pose', p)\" && (ros2 run opennav_docking opennav_docking --ros-args --params-file /tmp/lab_docking.yaml -p use_sim_time:=true &) && sleep 5 && ros2 lifecycle set /docking_server configure && ros2 lifecycle set /docking_server activate && wait"
```

Then the mission (T4), one cycle, error measured against the real file:

```bash
$RUN "$ROS && python3 -c \"import yaml; d = yaml.safe_load(open('src/amr_mission/config/mission.yaml')); d['cycles'] = 1; yaml.safe_dump(d, open('/tmp/lab_mission.yaml', 'w'))\" && ros2 run amr_mission mission --ros-args -p mission_config:=/tmp/lab_mission.yaml -p docking_config:=/ros2_ws/src/amr_bringup/config/docking.yaml -p decisions_file:=/contracts/decisions.yaml"
```

**What you will see (expected):** the robot stops about 0.5 m short of the yellow charger block and the docking server reports **success**. It has no way to know: with `use_external_detection_pose` left at its default `false` it trusts its own database pose, and with `use_battery_status: false` "charging" means only "reached the pose". The mission log shows the truth:

```
cycle 1: dock attempt 1 -> succeeded, action next
cycle 1: docked, position error 0.50x m
```

Repeat with the mission's `docking_config:=/tmp/lab_docking.yaml` (it must run in the same container as the copy, so put both in one `$RUN` line): now the error reads about 0.00 m although the robot is still 0.5 m from the charger. **The error is only as true as the pose it is measured against.**

**Restore:** Ctrl-C in T5 and start the docking server with the real file (the block above).

**Lines that explain it:**

`ros2_ws/src/amr_bringup/config/docking.yaml` lines 19-22 and 25-29:

```yaml
    charger_1:
      type: "simple_charging_dock"
      frame: map
      pose: [6.0, 0.0, 0.0] # placeholder charger x (m), y (m), yaw (rad); set on the PC
      docking_threshold: 0.05 # m, how close the robot must be to the charger to count as docked
      staging_x_offset: -0.7 # m, staging pose sits this far in front of the charger
      staging_yaw_offset: 0.0 # rad
      use_stall_detection: false
      use_battery_status: false
```

`ros2_ws/src/amr_mission/amr_mission/mission.py` lines 85-92 (`measure_dock_error`): the robot's `map -> base_link` position from TF, then `pose_error_m(position.x, position.y, dock_xy[0], dock_xy[1])`, where `dock_xy` came from the `docking_config` file the mission was given (line 165: `dock_xy = load_dock_xy(docking_path, config.dock_id)`).

Nav2 docs, Docking Server: `<dock_name>.use_external_detection_pose`: "Default: `false`. Whether to use external detection topic for dock or use the databases' pose." `<dock_name>.docking_threshold`: "Default: `0.05`. If not using stall detection, the pose threshold to the docking pose where `isDocked() = true`." `<dock_name>.use_battery_status`: "Default: `true`. Whether to use the battery state message or `isDocked()` for `isCharging()`." `<dock_name>.staging_x_offset`: "Default: `-0.7`. Staging pose offset forward (negative) of dock pose (m)." (source: `core_servers/configuring_docking_server.md`)

---

## Lab 5.2 The docking server is not running

This is the state of the repo today: no launch file starts `opennav_docking`.

**Break:** start T1-T3 and the mission (T4 line from lab 5.1) but **not** T5.

**What you will see (expected):** pick-up and drop-off succeed, then the mission prints `"DockRobot" action server not available, waiting...` once a second, forever. Nothing fails, nothing times out, no report is printed: the run just hangs at the dock step.

**Restore:** start T5 (the docking server block above); the waiting mission continues on its own once the server is active.

**Lines that explain it:**

`ros2_ws/src/amr_mission/amr_mission/mission.py` lines 115-116: `if goal == "dock":` / `return self.navigator.dockRobotByID(self.config.dock_id)`.

`nav2_simple_commander/robot_navigator.py` in the image (`/opt/ros/jazzy/lib/python3.12/site-packages/`), lines 410-412:

```python
        self.info("Waiting for 'DockRobot' action server")
        while not self.docking_client.wait_for_server(timeout_sec=1.0):
            self.info('"DockRobot" action server not available, waiting...')
```

`ros2_ws/src/amr_bringup/launch/nav.launch.py` lines 85-102: the nodes it starts (planner, controller, behaviours, smoother, Collision Monitor, map servers, two lifecycle managers). `docking_server` is not among them, and `lifecycle_manager_navigation`'s `node_names` in `nav2_params.yaml` line 291 does not list it either.

Fix for step 5 (Flow 1's call): add a `docking_server` node with `docking.yaml` to `nav.launch.py` and its name to `lifecycle_manager_navigation`'s `node_names`, so it is configured and activated with the rest of Nav2.
