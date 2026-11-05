# Algorithm card: ros2_ws/src/amr_bringup/launch/localize.launch.py

## 1. Purpose

Find where the robot is on a saved map. It starts the EKF (which fuses wheel odometry and IMU, see the EKF card) and Nav2's localization (AMCL, a particle filter that matches the lidar to the map), and reads Karthik's choice of sensors from the decisions file.

## 2. Inputs and outputs

- Input: the saved map `maps/warehouse.yaml` (launch argument `map`, container path); `config/ekf.yaml`; the decisions file at `POC_DECISIONS` (default `/contracts/decisions.yaml`), which holds `p2_2_ekf_fuses`.
- Output: the EKF node (`ekf_filter_node`); the map server and AMCL nodes from Nav2; the transform `map -> odom` (from AMCL) and `odom -> base_link` (from the EKF).
- Units: metres and radians; the map YAML gives resolution in metres per cell.

## 3. Algorithm

1. Read the decisions file. The file is plain YAML that the Tutor edits when Karthik decides; the launch reads it at start-up, so no code changes. `ros2_ws/src/amr_bringup/launch/localize.launch.py:load_decisions`
2. Load the EKF parameters from `ekf.yaml` and check the decision: only `wheel_odometry` and `imu` are allowed, and at least one must be listed. `ros2_ws/src/amr_bringup/launch/localize.launch.py:ekf_parameters_for_decisions`
3. Switch off a sensor not chosen by setting its 15-flag config to all false. The EKF then ignores the topic but keeps the node running. `ros2_ws/src/amr_bringup/launch/localize.launch.py:ekf_parameters_for_decisions`
4. Start the EKF node with those parameters and `use_sim_time`. `ros2_ws/src/amr_bringup/launch/localize.launch.py:generate_launch_description`
5. Include Nav2's localization launch with the map, sim time, autostart and the Nav2 parameters. It starts `map_server`, which publishes the saved map, and AMCL. `ros2_ws/src/amr_bringup/launch/localize.launch.py:generate_launch_description`
6. Inside AMCL (Nav2, not in this file): a cloud of particles, each a possible pose, is spread over the map. Each particle is weighted by how well the lidar scan matches the map from that pose. The cloud is resampled around the good ones. The mean is published as `map -> odom`, and the cloud narrows as the robot moves. `ros2_ws/src/amr_bringup/launch/localize.launch.py:generate_launch_description` (the include that starts AMCL)

## 4. Parameters and decisions

- `p2_2_ekf_fuses`: Karthik's decision (default: both sensors) in `projects/poc-shared/contracts/decisions.yaml`.
- `map`: default `/ros2_ws/src/amr_bringup/maps/warehouse.yaml`, the file saved in block P2-2.
- Nav2 parameters: the default file from `nav2_bringup`. B11 replaces it with the project's own file.
- `use_sim_time: true`: coder default.

## 5. What breaks

- A decisions file with a typo in a sensor name: the launch stops with "unknown sensor(s)", so the choice is never silently ignored.
- Both sensors off: the launch stops with "at least one sensor", because the filter would have no input.
- The map file missing: map_server fails; AMCL has nothing to match, and no `map -> odom` appears.
- The robot starts far from where AMCL thinks it is: the particles cannot find the pose. The gate uses a 2-D pose estimate in RViz to fix it.
- The decisions file not mounted (run outside the container): the launch cannot open `/contracts/decisions.yaml` and stops at start-up.

## 6. Diagram

```mermaid
flowchart LR
    A[decisions.yaml] --> B[ekf_parameters_for_decisions]
    C[ekf.yaml] --> B
    B --> D[EKF node]
    E[saved map] --> F[map_server]
    F --> G[AMCL particle filter]
    H[/scan] --> G
    D --> I[odom to base_link]
    G --> J[map to odom]
```
