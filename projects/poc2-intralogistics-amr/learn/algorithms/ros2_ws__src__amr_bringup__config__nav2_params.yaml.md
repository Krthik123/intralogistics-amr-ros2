# Algorithm card: ros2_ws/src/amr_bringup/config/nav2_params.yaml

## 1. Purpose

Hold every Nav2 setting for the AMR in one file: the Smac 2D route planner, the MPPI path follower, the costmaps that show obstacles, the speed limits, the keepout and speed masks, and the lifecycle order.

## 2. Inputs and outputs

- Input: this YAML file, read by nav.launch.py (through the merged file it writes).
- Output: a set of ROS 2 parameters per node. Units follow each line: metres, seconds, m/s, rad/s, m/s squared, cells.
- Key numbers: controller_frequency 20 Hz, MPPI batch_size 2000 sampled speed sequences of 56 steps, each step 0.05 s (so a 2.8 s look-ahead), costmap resolution 0.05 m per cell, robot radius 0.20 m.

## 3. Algorithm

1. Planner (Smac 2D): the route from the robot to the goal is searched on a 2-D grid of the global costmap. The search is A*-style, with cost_travel_multiplier making cells near walls expensive. Then the route is smoothed by the smoother block (w_smooth and w_data trade smoothness against staying close to the search path). `ros2_ws/src/amr_bringup/launch/nav.launch.py:launch_setup`
2. Controller (MPPI): every 0.05 s, sample batch_size random speed sequences around the last command (vx_std and wz_std set the spread), roll each one forward 56 steps with the DiffDrive model, score each by the cost critics (collision cost, goal distance, path following, angle), and average the best ones with a softmax (temperature sets how sharp the choice is). `ros2_ws/src/amr_bringup/launch/nav.launch.py:launch_setup`
3. Goal checks: the general goal checker says the goal is reached within 0.25 m and 0.25 rad; the progress checker fails the goal when the robot moves less than 0.5 m in 10 s. `ros2_ws/src/amr_bringup/launch/nav.launch.py:launch_setup`
4. Local costmap: a 3 m by 3 m window that moves with the robot. Laser hits mark obstacle cells, and the inflation layer spreads a cost that falls with distance out to 0.55 m, so the path keeps clear of walls. `ros2_ws/src/amr_bringup/launch/nav.launch.py:launch_setup`
5. Global costmap: the whole map, with static walls, the laser obstacles, the same inflation, and two filters: the keepout filter (black cells forbidden) and the speed filter (percent of maximum speed). `ros2_ws/src/amr_bringup/launch/nav.launch.py:launch_setup`
6. Velocity smoother: caps how fast the speed command can change (max_accel 2.5 m/s squared forward, 3.2 rad/s squared turning) and how fast it may be; stops the robot if commands stop for 1 s. `ros2_ws/src/amr_bringup/launch/nav.launch.py:launch_setup`
7. Filter info servers and map servers: each mask file is served on its own topic, and the info server tells the costmap how to read it (type 0 for keepout, type 1 for speed percent, base 0, multiplier 1). `ros2_ws/src/amr_bringup/launch/nav.launch.py:merged_parameter_file`
8. Lifecycle managers: list the nodes that must be started in order, and activate them. `ros2_ws/src/amr_bringup/launch/nav.launch.py:launch_setup`

## 4. Parameters and decisions

- planner_server.GridBased.plugin nav2_smac_planner::SmacPlanner2D; tolerance 0.125 m; max_planning_time 2.0 s; cost_travel_multiplier 2.0. Values from the Nav2 Smac 2D configuration page (Jazzy), the plugin name checked against that page.
- controller_server.FollowPath.plugin nav2_mppi_controller::MPPIController; batch_size 2000 (the plan's "about 2,000"; the Jazzy default is 1000); time_steps 56; model_dt 0.05 (equals 1 / controller_frequency, as the MPPI page says it should). Values from the MPPI page, Jazzy.
- Critic weights (ConstraintCritic 4.0, GoalCritic 5.0, CostCritic 3.81, PathAlignCritic 10.0, PathFollowCritic 5.0, PathAngleCritic 2.2): coder defaults from the MPPI example config, to tune in P2-3.
- local_costmap.robot_radius 0.2 m and inflation_radius 0.55 m: coder defaults. Karthik does not decide these; the plan's P2-3 break-it drill tests the inflation radius.
- velocity limits (vx_max 0.5 m/s, vx_min -0.35, wz_max 1.9 rad/s): coder defaults.
- Safety zone distances are NOT in this file. They come from decisions.yaml through zone_geometry.py (Karthik's P2-3 decision).

## 5. What breaks

- inflation_radius too large (for example 2.0 m): every corridor between shelves looks blocked, so the robot refuses to pass between them. This is the P2-3 break-it drill.
- batch_size too small (for example 50): the sampled speed sequences miss the good ones, and the robot wobbles or cuts corners near walls.
- model_dt not equal to 1 / controller_frequency: the predicted paths run faster or slower than the real robot, so it oscillates.
- Plugin name wrong (for example "SmacPlanner2D" without the package): the planner server fails to configure, and the lifecycle manager reports the node as failed.
- speed_limit_topic not matching the speed filter: the speed mask has no effect and the robot drives at full speed in the slow aisle.
- Global costmap resolution different from the map: the walls in the plan are shifted or distorted.

## 6. Diagram

```mermaid
flowchart LR
    G[goal] --> P[Smac 2D planner]
    P --> C[MPPI controller]
    L[local costmap] --> C
    C --> S[velocity smoother]
    S --> Z[Collision Monitor]
    Z --> R[robot cmd_vel]
    K[keepout and speed filters] --> P
```
