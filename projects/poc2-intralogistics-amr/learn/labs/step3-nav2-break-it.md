# Step 3 break-it labs: costmaps and the Collision Monitor

**Written 2026-11-29, NOT RUN.** Start the stack first: [README.md](README.md) (T1 simulator, T2 localization; T3 is replaced by the lab's Nav2 line). Every command uses `$RUN`, which carries `ROS_DOMAIN_ID` and `GZ_PARTITION`.

Words. **Costmap** = a grid over the floor where each cell holds a cost from 0 (free) to 254 (lethal: the robot's centre may not be there). **Inflation** = spreading cost outward from each obstacle so paths keep a margin. **Obstacle layer** = the costmap layer that marks what the lidar sees now. **Collision Monitor** = a separate safety node that watches the lidar and slows or stops the wheel command, whatever the planner wants.

A drive goal for all three labs (T4), a point in the aisle between the shelf rows, on the far side:

```bash
$RUN "$ROS && ros2 action send_goal /navigate_to_pose nav2_msgs/action/NavigateToPose '{pose: {header: {frame_id: map}, pose: {position: {x: 5.0, y: 4.0}, orientation: {w: 1.0}}}}'"
```

(map 5, 4 = world 5, 0: the middle of the aisle, east of the shelves.)

---

## Lab 3.1 Huge inflation radius

**Break (T3, instead of the normal Nav2 line):**

```bash
$RUN "$ROS && sed 's/inflation_radius: 0.55/inflation_radius: 3.0/' src/amr_bringup/config/nav2_params.yaml > /tmp/lab_nav2.yaml && ros2 launch amr_bringup nav.launch.py params_file:=/tmp/lab_nav2.yaml"
```

Check it took (T4): `$RUN "$ROS && ros2 param get /global_costmap/global_costmap inflation_layer.inflation_radius"` → `3.0`.

**What you will see (expected):** in RViz or Foxglove, the cost halo around every shelf and wall grows from about half a metre to 3 m, so the whole 2.4 m gap between the shelf rows is shaded. The cost is still below lethal there (lethal is only inside the robot radius, 0.2 m), so a path usually still exists, but the planner now pays for every cell near anything: the path bends to stay in the widest open space, and the robot may crawl or wobble in the aisle because the MPPI path follower scores every nearby cell as costly. A goal close to a wall may fail to plan.

**Restore:** Ctrl-C in T3, then start T3 with the normal line (`ros2 launch amr_bringup nav.launch.py`, no `params_file`).

**Lines that explain it:**

`ros2_ws/src/amr_bringup/config/nav2_params.yaml` lines 209-212 (local costmap) and 244-247 (global):

```yaml
    inflation_layer:
      plugin: "nav2_costmap_2d::InflationLayer"
      cost_scaling_factor: 3.0        # how fast the cost falls off with distance
      inflation_radius: 0.55          # metres; costs spread this far from each obstacle
```

`nav2_params.yaml` line 37: `cost_travel_multiplier: 2.0     # higher = keep farther from costly cells` (the planner's price for cost).

Nav2 docs, Inflation Layer: "This layer places an exponential decay functions around obstacles to increase cost to traverse near collision. It also places a lethal cost around obstacles within the robot's fully inscribed radius". `inflation_radius`: "Default: `0.55`. Radius to inflate costmap around lethal obstacles." `cost_scaling_factor`: "Default: `10.0`. Exponential decay factor across inflation radius." (docs.nav2.org source: `core_servers/costmap_2d/costmap_plugins/inflation.md`)

Question to answer after: why did a 3 m radius not block the 2.4 m aisle completely? (Answer is in the quote: only the inscribed radius is lethal; the rest is cost that decays.)

---

## Lab 3.2 Remove the obstacle layer

**Break (T3):** both costmaps lose the layer that marks live lidar hits; the saved map (static layer) stays.

```bash
$RUN "$ROS && sed -e 's/plugins: \[\"obstacle_layer\", \"inflation_layer\"\]/plugins: [\"inflation_layer\"]/' -e 's/plugins: \[\"static_layer\", \"obstacle_layer\", \"inflation_layer\"\]/plugins: [\"static_layer\", \"inflation_layer\"]/' src/amr_bringup/config/nav2_params.yaml > /tmp/lab_nav2.yaml && grep -n 'plugins:' /tmp/lab_nav2.yaml && ros2 launch amr_bringup nav.launch.py params_file:=/tmp/lab_nav2.yaml"
```

The `grep` must print the two shortened lists before Nav2 starts; if it prints the old lists, the `sed` did not match and the lab did not break anything.

Then drop a box in the robot's way (T4), on the straight line to the goal (world 2, 0 = map 2, 4), and send the goal above:

```bash
$RUN "$ROS && printf '<?xml version=\"1.0\"?><sdf version=\"1.9\"><model name=\"lab_box\"><static>true</static><pose>2 0 0.25 0 0 0</pose><link name=\"link\"><collision name=\"c\"><geometry><box><size>0.5 0.5 0.5</size></box></geometry></collision><visual name=\"v\"><geometry><box><size>0.5 0.5 0.5</size></box></geometry></visual></link></model></sdf>' > /tmp/lab_box.sdf && ros2 run ros_gz_sim create -world warehouse -file /tmp/lab_box.sdf -name lab_box"
```

**What you will see (expected):** the costmaps show no box (only walls and shelves from the saved map), so the planned path goes straight through it. The robot drives at the box. It still does not hit it: the Collision Monitor slows it inside 1.5 m and stops it inside 0.5 m, because the Monitor reads the lidar itself and does not use the costmap. The robot then sits stopped in front of the box; Nav2 sees no progress and after about 10 s starts recoveries (spin, back up), and the goal finally fails.

**Restore:** Ctrl-C in T3 and start the normal Nav2 line. Remove the box: `$RUN "$ROS && gz service -s /world/warehouse/remove --reqtype gz.msgs.Entity --reptype gz.msgs.Boolean --timeout 2000 --req 'name: \"lab_box\" type: MODEL'"` (or restart T1).

**Lines that explain it:**

`nav2_params.yaml` line 194 (local) and line 225 (global):

```yaml
    plugins: ["obstacle_layer", "inflation_layer"]
    plugins: ["static_layer", "obstacle_layer", "inflation_layer"]
```

`nav2_params.yaml` lines 58-59 (why it gives up): `required_movement_radius: 0.5   # metres the robot must move in movement_time_allowance` and `movement_time_allowance: 10.0   # seconds; otherwise the goal counts as stuck`.

`ros2_ws/src/amr_bringup/config/collision_monitor.yaml` lines 10-11 (the Monitor sits after the planner and the smoother, on the last wheel command):

```yaml
    cmd_vel_in_topic: "cmd_vel_smoothed"  # input: from the velocity smoother
    cmd_vel_out_topic: "cmd_vel"          # output: to the robot
```

Nav2 docs, Obstacle Layer: "This costmap layer implements a plugin that uses 2D raycasting for 2D lidars, depth, or other sensors." Costmap 2D `plugins`: "Default: `["static_layer", "obstacle_layer", "inflation_layer"]`. List of mapped plugin names for parameter namespaces and names." Collision Monitor: "It performs several collision avoidance related tasks using incoming data from the sensors, bypassing the costmap and trajectory planners, to monitor for and prevent potential collisions at the emergency-stop level." (sources: `costmap_2d/costmap_plugins/obstacle.md`, `costmap_2d/index.md`, `collision_monitor/configuring_collision_monitor_node.md`)

---

## Lab 3.3 Collision Monitor zone shrunk

The zone sizes are not in `collision_monitor.yaml`; `nav.launch.py` computes them from `decisions.yaml` at start-up. The lab gives Nav2 a **copy** of `decisions.yaml` with tiny zones (the real contract file is never edited; Flow 1 uses it).

**Break (T3), best run together with lab 3.2's broken params so nothing else stops the robot:**

```bash
$RUN "$ROS && sed -e 's/slow_distance_m: 1.5/slow_distance_m: 0.10/' -e 's/stop_distance_m: 0.5/stop_distance_m: 0.05/' /contracts/decisions.yaml > /tmp/lab_decisions.yaml && grep -n '_distance_m' /tmp/lab_decisions.yaml && POC_DECISIONS_FILE=/tmp/lab_decisions.yaml ros2 launch amr_bringup nav.launch.py params_file:=/tmp/lab_nav2.yaml"
```

(`/tmp/lab_nav2.yaml` must be made first by the lab 3.2 `sed`, in the same command; or drop the `params_file:=` part to keep the obstacle layer.) Check the zone (T4): `$RUN "$ROS && ros2 topic echo --once /polygon_stop"` prints corners about 0.30 m ahead of the robot centre (0.25 m body + 0.05 m), not 0.75 m.

**What you will see (expected):** with the obstacle layer gone too, nothing sees the box in time: the stop zone reaches only 5 cm past the bumper, so the robot touches or pushes against the box before 4 lidar points fall inside the zone. With the obstacle layer kept, the planner still steers around the box and you see no difference, which is the point: the Collision Monitor is the last layer, and each layer hides the other's mistakes.

**Restore:** Ctrl-C in T3, start the normal Nav2 line (no `POC_DECISIONS_FILE`, no `params_file`), remove the box as in 3.2.

**Lines that explain it:**

`projects/poc-shared/contracts/decisions.yaml` lines 95-97 (Karthik's decision P2-3, read only):

```yaml
p2_3_slow_and_stop_zones:
  slow_distance_m: 1.5 # metres from the robot where it slows down.
  stop_distance_m: 0.5 # metres from the robot where it stops.
```

`ros2_ws/src/amr_bringup/launch/zone_geometry.py` lines 62-65 (why the copy wins):

```python
    for variable in ("POC_DECISIONS_FILE", "POC_DECISIONS"):
        override = os.environ.get(variable)
        if override:
            return Path(override)
```

`zone_geometry.py` lines 98-99 (why 0.05 / 0.10 is allowed but 0.5 / 0.1 is refused): `if not 0.0 < stop < slow:` / `raise ValueError(...)`.

`collision_monitor.yaml` lines 19-22:

```yaml
    PolygonStop:
      type: "polygon"
      action_type: "stop"                 # robot stops when enough scan points are inside
      min_points: 4                       # scan points needed inside the zone to trigger
```

Nav2 docs, Collision Monitor: "**Stop model**: Define a zone and a point threshold. If `min_points` or more obstacle points appear inside this area, stop the robot until the obstacles will disappear." `min_points`: "Default: `4`. Minimum number of data readings within a zone to trigger the action." And the limit you must say out loud in an interview: "this does not provide hard real-time safety certifications". (source: `collision_monitor/configuring_collision_monitor_node.md`)
