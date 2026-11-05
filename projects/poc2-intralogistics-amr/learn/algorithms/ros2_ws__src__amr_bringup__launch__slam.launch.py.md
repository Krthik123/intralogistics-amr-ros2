# Algorithm card: ros2_ws/src/amr_bringup/launch/slam.launch.py

## 1. Purpose

Build a 2-D map of the warehouse while the robot drives, using slam_toolbox. The map is saved later (block P2-2) and reused for localization.

## 2. Inputs and outputs

- Input: `/scan` (LaserScan, 10 Hz), transforms `odom -> base_link` and `base_link -> laser`, and `/clock` for time.
- Output: the map on `/map` (OccupancyGrid, the grid of free, occupied and unknown cells) and the `map -> odom` transform.
- Launch argument: `use_sim_time`, text `true` or `false`, default `true`.
- Units: metres for cell size and positions; the map is an occupancy grid at slam_toolbox's default resolution.

## 3. Algorithm

1. Find the slam_toolbox package share folder, so the launch uses the installed copy of its launch file. `ros2_ws/src/amr_bringup/launch/slam.launch.py:generate_launch_description`
2. Include slam_toolbox's `online_async_launch.py`, which starts the mapping node in asynchronous mode: scans are queued and processed as the CPU allows, so no scan is dropped. `ros2_ws/src/amr_bringup/launch/slam.launch.py:generate_launch_description`
3. Pass `use_sim_time` through, so the mapper timestamps scans on Gazebo's clock. `ros2_ws/src/amr_bringup/launch/slam.launch.py:generate_launch_description`
4. Inside slam_toolbox (not in this file): each scan is matched against the map built so far (scan matching, a best-fit search over small moves of the robot). The best match moves the robot's estimated pose, and the scan's free and occupied cells are written into the grid. Loop closure looks for a return to a place already mapped and corrects the drift. Named here so Karthik knows what runs behind this include. `ros2_ws/src/amr_bringup/launch/slam.launch.py:generate_launch_description` (the include that starts it)

## 4. Parameters and decisions

- `use_sim_time`: default `true`. Coder default; required because the robot runs on Gazebo time.
- slam_toolbox's default parameter file is used. Tuning is not a Karthik decision in the plan.

## 5. What breaks

- `use_sim_time` false: scans and transforms do not line up in time; the map smears or slam_toolbox skips scans.
- No odometry: scan matching has no starting guess, and the map drifts badly on long straight aisles.
- The robot driven too fast: scans between two poses do not overlap enough to match, so the map breaks into pieces.
- A shelf that the lidar sees only through a gap: the map shows a wall that is not there. Check the map against the world file.

## 6. Diagram

```mermaid
flowchart LR
    A[/scan] --> B[slam_toolbox async]
    C[odom to base_link] --> B
    B --> D[scan matching to best pose]
    D --> E[write free and occupied cells]
    E --> F[loop closure]
    F --> G[/map and map to odom]
```
