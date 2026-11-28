# Algorithm card: ros2_ws/src/amr_bringup/config/slam.yaml

## 1. Purpose

Settings for slam_toolbox (SLAM: simultaneous localization and mapping, building a map while working out where the robot is on it). It is the stock ROS 2 Jazzy `mapper_params_online_async.yaml` with one change: `base_frame: base_link`, because this robot has no `base_footprint` frame.

## 2. Inputs and outputs

- Read by: slam_toolbox, through the `slam_params_file` launch argument set in `slam.launch.py`.
- Input topics and frames it names: `/scan`, frames `odom`, `map`, `base_link`.
- Output it shapes: the `/map` grid (0.05 m cells) and the `map -> odom` transform, published every 0.02 s.
- Units: metres, radians, seconds.

## 3. Algorithm

1. slam.launch.py passes this file to slam_toolbox's own launch file. `ros2_ws/src/amr_bringup/launch/slam.launch.py:generate_launch_description`
2. Frames: slam_toolbox looks up `odom -> base_link` (from the EKF started in the same launch) for each scan's starting guess. `ros2_ws/src/amr_bringup/launch/slam.launch.py:generate_launch_description`
3. Scan selection: the first scan is always used. After it, a scan is used only if at least 0.5 s passed since the last used scan (`minimum_time_interval`) and the robot moved at least about 0.45 m (0.8 x the square of `minimum_travel_distance` 0.5 m, compared with the squared distance). Because `check_min_dist_and_heading_precisely` is false, turning in place does not pass this check, even past 0.5 rad; `minimum_travel_heading` is only checked occasionally inside the mapper (source: slam_toolbox `src/slam_toolbox_common.cpp`, `shouldProcessScan`, branch jazzy). `ros2_ws/src/amr_bringup/launch/slam.launch.py:generate_launch_description` (the include that starts slam_toolbox)
4. Scan matching: search 0.5 m around the guess at 0.01 m steps (`correlation_search_space_*`) and +-0.349 rad of heading, for the pose where the scan best fits the map. `ros2_ws/src/amr_bringup/launch/slam.launch.py:generate_launch_description`
5. Loop closure: when the robot is within 3 m (`loop_search_maximum_distance`) of an old part of the map and a chain of at least 10 scans matches well, the pose graph is corrected by the Ceres solver (a least-squares optimiser). `ros2_ws/src/amr_bringup/launch/slam.launch.py:generate_launch_description`
6. Every 5 s (`map_update_interval`) the grid is redrawn and published. `ros2_ws/src/amr_bringup/launch/slam.launch.py:generate_launch_description`

## 4. Parameters and decisions

- `base_frame: base_link`: the one change from stock, found on the PC (with `base_footprint` every scan failed with 'Failed to compute odom pose'). Coder fix.
- `resolution: 0.05`, `max_laser_range: 20.0`, all matcher and loop-closure numbers: stock values, not tuned. Not a Karthik decision.
- `mode: mapping`: builds a new map; localization on the saved map is done by AMCL instead.

## 5. What breaks

- `base_frame` back to `base_footprint`: no map at all.
- `minimum_travel_distance` too large on short aisles: too few scans, gaps in the walls.
- Long spins in place: no new scans are added while turning (see step 3), so the map is not updated until the robot drives on.
- `correlation_search_space_dimension` too small for the odometry error: matches fail and the map doubles walls.
- `do_loop_closing: false`: drift is never corrected; the end of a loop does not meet its start.

## 6. Diagram

```mermaid
flowchart LR
    A[/scan] --> B{0.5 s passed and moved about 0.45 m?}
    C[odom to base_link] --> D
    B -->|yes| D[scan matching, 0.5 m window]
    D --> E[pose graph]
    E --> F{near an old place?}
    F -->|yes| G[loop closure, Ceres]
    G --> E
    E --> H[grid every 5 s: /map]
```
