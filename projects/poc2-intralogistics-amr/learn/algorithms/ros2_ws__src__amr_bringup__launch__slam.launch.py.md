# Algorithm card: ros2_ws/src/amr_bringup/launch/slam.launch.py

## 1. Purpose

Build a 2-D map of the warehouse while the robot drives, using slam_toolbox (SLAM: simultaneous localization and mapping, building the map and finding the robot on it at the same time). It also starts the EKF, because slam_toolbox needs the `odom -> base_link` transform and nothing else publishes it. The map is saved later (block P2-2) and reused for localization.

## 2. Inputs and outputs

- Input: `/scan` (LaserScan, 10 Hz), `/odom` and `/imu` (for the EKF), transform `base_link -> laser`, `/clock` for time, and the decisions file (`POC_DECISIONS` environment variable, else the default path in `localize.launch.py`).
- Config: `config/ekf.yaml` (EKF) and `config/slam.yaml` (slam_toolbox).
- Output: the map on `/map` (OccupancyGrid, the grid of free, occupied and unknown cells), the `map -> odom` transform (slam_toolbox) and the `odom -> base_link` transform (EKF).
- Launch argument: `use_sim_time`, text `true` or `false`, default `true`.
- Units: metres for cell size and positions; the grid is 0.05 m per cell (`resolution` in `config/slam.yaml`).

## 3. Algorithm

1. Find the slam_toolbox and amr_bringup share folders, so the launch uses the installed copies of their files. `ros2_ws/src/amr_bringup/launch/slam.launch.py:generate_launch_description`
2. Load `localize.launch.py` from the same folder as a module, so the EKF rules live in one place and SLAM and localization can never disagree on them. `ros2_ws/src/amr_bringup/launch/slam.launch.py:_localize_module`
3. Read Karthik's decisions file and build the EKF parameters from `config/ekf.yaml` with the same function localization uses (it turns off the sensor not chosen). `ros2_ws/src/amr_bringup/launch/slam.launch.py:generate_launch_description` (calls `ekf_parameters_for_decisions`)
4. Start the EKF node on the clock the `use_sim_time` argument names (simulated time by default), the same argument the mapper gets in step 6, so both stamp on one clock (`tests/test_launch_clock.py` pins it). Gazebo's own diff-drive transform is not bridged into ROS, so the EKF is the only source of `odom -> base_link`; without it slam_toolbox drops every scan ("queue is full"). `ros2_ws/src/amr_bringup/launch/slam.launch.py:generate_launch_description`
5. Include slam_toolbox's `online_async_launch.py` with `slam_params_file` = `config/slam.yaml`. Asynchronous mode: scans are queued and processed as the CPU allows. `ros2_ws/src/amr_bringup/launch/slam.launch.py:generate_launch_description`
6. Pass `use_sim_time` through, so the mapper timestamps scans on Gazebo's clock. `ros2_ws/src/amr_bringup/launch/slam.launch.py:generate_launch_description`
7. Inside slam_toolbox (not in this file): each scan is matched against the map built so far (scan matching, a best-fit search over small moves of the robot). The best match moves the robot's estimated pose, and the scan's free and occupied cells are written into the grid. Loop closure looks for a return to a place already mapped and corrects the drift. Named here so Karthik knows what runs behind this include. `ros2_ws/src/amr_bringup/launch/slam.launch.py:generate_launch_description` (the include that starts it)

## 4. Parameters and decisions

- `use_sim_time`: default `true`. Coder default; required because the robot runs on Gazebo time.
- `config/slam.yaml` is the stock ROS 2 Jazzy `mapper_params_online_async.yaml` with one change: `base_frame: base_link` (this robot has no `base_footprint` frame; with the stock value slam_toolbox logs 'Failed to compute odom pose' for every scan). Tuning is not a Karthik decision in the plan.
- EKF sensors: Karthik's decision `p2_2_ekf_fuses` (shared with localization).

## 5. What breaks

- `use_sim_time` false: scans and transforms do not line up in time; the map smears or slam_toolbox skips scans.
- EKF not started (or its sensors both off): no `odom -> base_link`, slam_toolbox drops every scan and no map appears.
- `base_frame` set back to `base_footprint`: 'Failed to compute odom pose' on every scan, no map.
- No odometry: scan matching has no starting guess, and the map drifts badly on long straight aisles.
- The robot driven too fast: scans between two poses do not overlap enough to match, so the map breaks into pieces.
- A shelf that the lidar sees only through a gap: the map shows a wall that is not there. Check the map against the world file.

## 6. Diagram

```mermaid
flowchart LR
    O[/odom and /imu] --> K[EKF]
    D0[decisions file] --> K
    K -->|odom to base_link| B[slam_toolbox async]
    A[/scan] --> B
    P[config/slam.yaml] --> B
    B --> M[scan matching to best pose]
    M --> E[write free and occupied cells]
    E --> F[loop closure]
    F --> G[/map and map to odom]
```
