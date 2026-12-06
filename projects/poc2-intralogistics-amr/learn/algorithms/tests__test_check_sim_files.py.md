# Algorithm card: tests/test_check_sim_files.py

## 1. Purpose

Prove that the sim-file check takes the bridged sensor topics from `sim.launch.py` itself. Before 2026-12-06 the check kept its own copy, `{"/scan", "/imu"}`. The plant v2 robot (2026-12-02) added a rear lidar on `/scan_rear`, and `sim.launch.py` bridged it, but the copy was not updated, so `make check` failed in CI (2026-12-03) although the bridge was right.

## 2. Inputs and outputs

- Input: `tools/check_sim_files.py`, loaded from its path, and the real `sim.launch.py`, robot model and world.
- Output: 5 pytest results in under 1 s. No ROS, no simulator.
- Run: `python3 -m pytest projects/poc2-intralogistics-amr/tests/test_check_sim_files.py -q` from the repo root.

## 3. Algorithm

1. Load the check as a module from its file path (`tools/` is not a package), then read the real launch file: it gives at least `/scan`, `/scan_rear` and `/imu`. `tests/test_check_sim_files.py:test_reads_the_rear_lidar_and_the_other_sensors_from_the_launch_file`
2. A ROS-to-Gazebo bridge (`]`) does not count as a sensor bridge; a Gazebo-to-ROS one (`[`) does, and a commented-out entry does not count (CodeRabbit, 2026-12-06). `tests/test_check_sim_files.py:test_a_ros_to_gazebo_bridge_does_not_count`, `test_a_commented_out_bridge_does_not_count`
3. A sensor whose topic is not bridged is reported with the same message CI printed. `tests/test_check_sim_files.py:test_an_unbridged_sensor_is_reported`
4. The real robot model and world pass. `tests/test_check_sim_files.py:test_the_robot_model_and_world_pass`

## 4. Parameters and decisions

- The separators come from the usage text of ros_gz_bridge's `parameter_bridge`: "@ == a bidirectional bridge, [ == a bridge from Gazebo to ROS, ] == a bridge from ROS to Gazebo". A sensor needs `@` or `[` to reach ROS.
- Reading the launch file's syntax tree, not running it: CI's plain-Python job has no ROS, and comments are not in the tree.

## 5. What breaks

- Someone copies a topic list back into the check: step 1 still passes, so review the check itself.
- `sim.launch.py` moves its bridge arguments into a YAML file: step 1 fails, and the check must learn to read that file.
- What these tests do not prove: that Gazebo really publishes on `/scan_rear`. The simulation system test covers that.

## 6. Diagram

```mermaid
flowchart LR
    A[sim.launch.py] -->|regex on bridge args| B[topics bridged Gazebo to ROS]
    C[model.sdf sensors] --> D{topic in B?}
    B --> D
    D -->|yes| E[pass]
    D -->|no| F[FAIL line, exit 1]
```
