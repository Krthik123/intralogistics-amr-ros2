# Restudy sheet: POC2 steps 1-3 (frames, SLAM + EKF, Nav2)

One page to reread before an explain-back. Every quote is copied from the file and line named
(paths are under `ros2_ws/src/amr_bringup/`). Written 2026-11-29.

## Step 1: the frame tree (who says where things are)

A **frame** is a named coordinate system; **TF** is the ROS service that keeps the links between frames.
Each link has exactly one publisher.

```
 map ──────────► odom ──────────► base_link ──┬──► laser     (0.1 m forward, 0.2 m up)
   slam_toolbox     EKF (ekf_node)             └──► imu_link  (0.1 m up)
   (mapping) or     fuses /odom + /imu             both: static_transform_publisher
   AMCL (saved map)                                in launch/sim.launch.py
```

- **map -> odom**: fixes slow drift. `slam_toolbox` publishes it while mapping (`config/slam.yaml` 16-18:
  `odom_frame: odom` / `map_frame: map` / `base_frame: base_link`); AMCL publishes it on a saved map
  (`launch/localize.launch.py` 60: "Nav2's localization bundle: map_server (serves the saved map) and amcl").
- **odom -> base_link**: smooth but drifts. The EKF only (`config/ekf.yaml` 11: `publish_tf: true  # publish odom -> base_link`).
  Gazebo's own TF is not bridged (`launch/sim.launch.py` 53: "Gazebo's own TF from the diff-drive plugin is not bridged").
- **base_link -> laser / imu_link**: fixed bolts (`launch/sim.launch.py` 52: "base_link -> laser (0.1 m forward, 0.2 m up), base_link -> imu_link (0.1 m up)").
- `base_link` origin: `models/amr/model.sdf` 3: "base_link (origin at the wheel axle, on the floor), laser, imu_link."

## Step 2: SLAM and the EKF (building the map, smoothing the pose)

```
 /odom (wheels) ─┐
                 ├─► EKF ──► odom->base_link ─┐
 /imu  (yaw) ────┘                            ├─► slam_toolbox ─► scan matching ─► pose graph ─► /map (grid)
 /scan (lidar) ───────────────────────────────┘                    loop closure ──┘   (5 cm cells)
```

- **Occupancy grid**: the map as a picture of cells, each free, occupied or unknown.
  `config/slam.yaml` 34: `resolution: 0.05` (5 cm per cell).
- **Scan matching**: slide the new lidar scan over the recent ones until the walls line up; that gives the move.
  `config/slam.yaml` 45: `use_scan_matching: true`; a new scan is used only after 0.5 m or 0.5 rad (47-48).
- **Loop closure**: when the robot comes back to a place it has seen, match against the old scans and pull the
  whole path straight. `config/slam.yaml` 55: `do_loop_closing: true`; searched within 3 m (54: `loop_search_maximum_distance: 3.0`).
- **EKF** (extended Kalman filter: predict from motion, correct with each sensor, weighted by trust):
  `config/ekf.yaml` 9-10: `frequency: 30.0` and `two_d_mode: true  # ... ignore z, roll and pitch`.
  Wheels give x, y, yaw, forward speed, turn rate (18-22: true at x, y, yaw, vx, vyaw); the IMU gives only
  yaw and turn rate (28-32), measured from the first reading (35: `imu0_relative: true`).

## Step 3: Nav2 (from goal to wheel command)

```
 goal ─► planner (Smac 2D) ─► path ─► controller (MPPI, 20 Hz) ─► velocity smoother ─► Collision Monitor ─► /cmd_vel
            reads global costmap         reads local costmap         cmd_vel_smoothed      stop / slow zones
            (map, static+obstacle+       (odom, 3 m window,
             inflation + keepout/speed)   obstacle+inflation)
```

- **Costmap**: the occupancy grid turned into a "how bad is it to be here" score per cell.
  Global: `config/nav2_params.yaml` 219 `global_frame: map`, 225 `plugins: ["static_layer", "obstacle_layer", "inflation_layer"]`.
  Local: 187 `global_frame: odom`, 190 `width: 3  # metres`, 194 `plugins: ["obstacle_layer", "inflation_layer"]`.
- **Inflation**: spread cost around every obstacle so paths keep a margin. 193 `robot_radius: 0.2`,
  212 `inflation_radius: 0.55  # metres; costs spread this far from each obstacle`, 211 `cost_scaling_factor: 3.0`.
- **Planner** (whole route, once per goal): 28 `plugin: "nav2_smac_planner::SmacPlanner2D"`, 29 `tolerance: 0.125`.
- **Controller** (next wheel command, many times a second): 66 `plugin: "nav2_mppi_controller::MPPIController"`,
  50 `controller_frequency: 20.0`; done at 62-63 `xy_goal_tolerance: 0.25` / `yaw_goal_tolerance: 0.25`.
- **Collision Monitor** (last safety check, independent of the planner): `config/collision_monitor.yaml`
  10-11 `cmd_vel_in_topic: "cmd_vel_smoothed"` -> `cmd_vel_out_topic: "cmd_vel"`; 21-22 `action_type: "stop"`
  with `min_points: 4`; 28 `action_type: "slowdown"`, 32 `slowdown_ratio: 0.4`. The zone shapes come from
  `decisions.yaml` at start-up (lines 2-5), not from this file.

## Say it in one breath

Wheels and IMU -> EKF -> odom->base_link; lidar + that -> slam_toolbox -> map and map->odom; Nav2 plans on the
inflated global costmap, MPPI follows on the local one, and the Collision Monitor can still stop or slow the
command before it reaches the wheels.
