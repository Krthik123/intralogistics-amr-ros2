# Algorithm card: tests/test_launch_clock.py

## 1. Purpose

Prove that both nodes of the SLAM launch use the same clock. The EKF (the filter that turns wheel odometry into the odom -> base_link transform) and slam_toolbox (the mapper) must both read the `use_sim_time` launch argument. Before 2026-11-29 the EKF had `True` typed in, so a wall-clock replay (`use_sim_time:=false`) left the EKF waiting for a simulated clock and the mapper without odom -> base_link (CodeRabbit, Q10).

## 2. Inputs and outputs

- Input: `ros2_ws/src/amr_bringup/launch/slam.launch.py`, read as a Python syntax tree (ROS 2 launch is not installed on the PC).
- Output: 2 pytest results in under 1 s. No ROS.
- Run: `python3 -m pytest projects/poc2-intralogistics-amr/tests/test_launch_clock.py -q` from the repo root.

## 3. Algorithm

1. Find the `Node(...)` call whose executable is `ekf_node`. `tests/test_launch_clock.py:_node_call`
2. Find the value given to `use_sim_time` in that node's parameters. `tests/test_launch_clock.py:_sim_time_value`
3. The value must not be a typed constant and must contain `LaunchConfiguration("use_sim_time")`. `tests/test_launch_clock.py:_reads_the_argument`, `tests/test_launch_clock.py:test_the_ekf_follows_the_use_sim_time_argument`
4. The mapper reads the same argument, and the argument still defaults to true (the simulator). `tests/test_launch_clock.py:test_the_mapper_follows_the_same_argument`

## 4. Parameters and decisions

- Reading the syntax tree, not running the launch: the PC has no ROS; the tree is enough to see where the value comes from.
- Default true: `make sim` and the demo run on Gazebo's clock; false is only for replaying a real log (step 8).

## 5. What breaks

- Someone types `use_sim_time: True` into the EKF again: step 3 fails.
- Someone renames the argument in one place only: step 3 or step 4 fails.
- What these tests do not prove: that the EKF really publishes odom -> base_link on a replay. That needs the image and the Intel log (step 8, Karthik's yes).

## 6. Diagram

```mermaid
flowchart LR
    A[slam.launch.py] -->|syntax tree| B[find ekf_node]
    B --> C[use_sim_time value]
    C --> D{"LaunchConfiguration('use_sim_time')?"}
    A --> E[mapper parameters]
    E --> F{same argument, default true?}
    D -->|yes| G[pass]
    F -->|yes| G
```
