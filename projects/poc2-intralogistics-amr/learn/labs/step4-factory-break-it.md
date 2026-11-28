# Step 4 break-it labs: where a station may stand

**Written 2026-11-29, NOT RUN.** Start the stack first: [README.md](README.md) (T1 simulator, T2 localization, T3 the normal Nav2 line). Every command uses `$RUN`, which carries `ROS_DOMAIN_ID` and `GZ_PARTITION`.

Words. **Station** = a named place the mission sends the robot to (`pick_up`, `drop_off`), given as x, y, yaw in the **map frame**. **Lethal cell** = a costmap cell where the robot's centre may not be (an obstacle, or closer to one than the robot's radius). **Mission** = the node that sends pick-up, drop-off, dock in order and retries a failed goal.

Both labs give the mission a **copy** of `mission.yaml` in `/tmp` with one station moved and `cycles: 1`. The real file is not edited. The copy is made with Python, so it works whatever station values Flow 1 has put in the file.

---

## Lab 4.1 A station inside a shelf

`shelf_north_mid` stands at world (-1, 1.5), which is map (-1, 5.5) (README: map y = world y + 4). The lab puts `pick_up` there.

**Break (T4):**

```bash
$RUN "$ROS && python3 -c \"import yaml; d = yaml.safe_load(open('src/amr_mission/config/mission.yaml')); d['stations']['pick_up'].update(x=-1.0, y=5.5); d['cycles'] = 1; yaml.safe_dump(d, open('/tmp/lab_mission.yaml', 'w'))\" && cat /tmp/lab_mission.yaml && ros2 run amr_mission mission --ros-args -p mission_config:=/tmp/lab_mission.yaml -p docking_config:=/ros2_ws/src/amr_bringup/config/docking.yaml -p decisions_file:=/contracts/decisions.yaml"
```

**What you will see (expected):** the goal is a lethal cell, so the global planner cannot end a path there (the goal tolerance is only 0.125 m, much less than the half-depth of the shelf, 0.3 m). Nav2 reports the goal as failed within a few seconds; the robot hardly moves. The mission log then shows the retry rule at work:

```
cycle 1: pick_up attempt 1 -> failed, action retry
cycle 1: pick_up attempt 2 -> failed, action retry
cycle 1: pick_up attempt 3 -> failed, action abort
report {"state": "failed", "completed": [], ...}
```

and the node exits with code 1. Drop-off and dock are never tried: the rule is `abort_and_report`, not `skip_station`.

**Restore:** nothing to undo; the copy lives in `/tmp` of a container that is removed on exit. Run the mission again without `mission_config:=/tmp/...`.

**Lines that explain it:**

`ros2_ws/src/amr_bringup/worlds/warehouse.sdf`, `shelf_north_mid`: `<pose>-1 1.5 0.9 0 0 0</pose>` and `<box><size>2.0 0.6 1.8</size></box>` (2 m long, 0.6 m deep).

`ros2_ws/src/amr_bringup/config/nav2_params.yaml` line 29: `tolerance: 0.125                # metres between the requested goal and the path end`.

`projects/poc-shared/contracts/decisions.yaml` lines 102-104 (Karthik's decision P2-4, read only):

```yaml
p2_4_mission_retry_rule:
  max_retries: 2 # count of retries of the same goal before the next rule applies.
  after_last_retry: abort_and_report # one of: abort_and_report (stop and report), skip_station (go to the next station).
```

`ros2_ws/src/amr_mission/amr_mission/mission_logic.py` lines 125-132:

```python
        # FAILED or UNKNOWN: use the retry rule.
        if self.retries_used < self.rules.max_retries:
            self.retries_used += 1
            return Action.RETRY
        if self.rules.after_last_retry == "skip_station":
            self.skipped.append(goal)
            return self._move_on(Action.SKIP)
        return self._fail()
```

Nav2 docs, Smac 2D planner, `tolerance`: "Default: `0.125`. Tolerance in meters between requested goal pose and end of path." Inflation Layer: "It also places a lethal cost around obstacles within the robot's fully inscribed radius". (sources: `planners_plugins/smac/smac_2d/configuring_smac_2d.md`, `core_servers/costmap_2d/costmap_plugins/inflation.md`)

How step 4 prevents it: `tests/test_factory_stations.py` (round 3, job 9) checks that every factory station sits in a free cell of the saved map, at least the robot radius away from any obstacle, before a simulator is ever started.

---

## Lab 4.2 A station given in world coordinates

Station B's pad is at world (6, 3.5). Copying those numbers straight into `mission.yaml` as `drop_off` is the easy mistake: in the map frame (6, 3.5) is world (6, -0.5), 4 m south of the pad.

**Break (T4):**

```bash
$RUN "$ROS && python3 -c \"import yaml; d = yaml.safe_load(open('src/amr_mission/config/mission.yaml')); d['stations']['drop_off'].update(x=6.0, y=3.5); d['cycles'] = 1; yaml.safe_dump(d, open('/tmp/lab_mission.yaml', 'w'))\" && ros2 run amr_mission mission --ros-args -p mission_config:=/tmp/lab_mission.yaml -p docking_config:=/ros2_ws/src/amr_bringup/config/docking.yaml -p decisions_file:=/contracts/decisions.yaml"
```

**What you will see (expected):** no error at all. The log says `drop_off attempt 1 -> succeeded`, but in Gazebo the robot stops in the empty east end of the aisle, not on the blue pad. This is the quietest kind of bug: every program did what it was told.

**Restore:** nothing to undo (the copy is in `/tmp`). To find the right numbers: map = world + (0, 4) for this map, or click the pad in RViz with "Publish Point" and read the map coordinates.

**Lines that explain it:**

`warehouse.sdf` line 3: `Coordinates are metres in the Gazebo world frame. Robot starts at (0, -4).` and station B: `<pose>6 3.5 0.005 0 0 0</pose>`.

`ros2_ws/src/amr_mission/config/mission.yaml` line 3: `# Units: metres for x and y, radians for yaw, all in the map frame.`

`ros2_ws/src/amr_bringup/launch/sim.launch.py` line 34: `arguments=["-file", model, "-name", "amr", "-x", "0.0", "-y", "-4.0", "-z", "0.075"],` (the spawn point, which became the map's origin when SLAM built the map).

`ros2_ws/src/amr_bringup/maps/warehouse.yaml`: `origin: [-8.030, -1.085, 0]`, `resolution: 0.050` (the map's lower-left corner in map metres: world y -5 sits at map y about -1).
