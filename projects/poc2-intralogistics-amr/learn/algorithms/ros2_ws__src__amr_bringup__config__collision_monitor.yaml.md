# Algorithm card: ros2_ws/src/amr_bringup/config/collision_monitor.yaml

## 1. Purpose

Set the static parts of the Collision Monitor, the last safety check between the robot's speed command and its wheels: topic names, the stop and slow zone names and actions, the slowdown ratio, and the laser settings.

## 2. Inputs and outputs

- Input: this YAML file, plus the two zone point strings that nav.launch.py adds from decisions.yaml.
- Input topics: cmd_vel_smoothed (speed command, m/s and rad/s), scan (laser ranges, metres).
- Output topics: cmd_vel (the checked speed command), collision_monitor_state, polygon_stop and polygon_slow (for display).

## 3. Algorithm

1. Take the speed command from the velocity smoother. `ros2_ws/src/amr_bringup/launch/nav.launch.py:launch_setup`
2. Place the two zones in front of the robot. Each zone is a polygon in the base_link frame. The stop zone is the small one, the slow zone the large one. `ros2_ws/src/amr_bringup/launch/nav.launch.py:merged_parameter_file`
3. Take the laser scan, keep only points whose height is between 0.15 m and 2.0 m (the floor and the ceiling are dropped), and transform them into the base_link frame. `ros2_ws/src/amr_bringup/launch/nav.launch.py:launch_setup`
4. Count the laser points inside each zone. A zone triggers when at least min_points (4) points fall inside it. `ros2_ws/src/amr_bringup/launch/nav.launch.py:launch_setup`
5. Act on the triggered zone. Stop zone: the speed is set to zero. Slow zone: the speed is multiplied by slowdown_ratio (0.4), so the robot keeps moving slowly. `ros2_ws/src/amr_bringup/launch/nav.launch.py:launch_setup`
6. Publish the checked command on cmd_vel, and keep publishing zero for stop_pub_timeout (2 s) after a stop, so a late command cannot restart the wheels. `ros2_ws/src/amr_bringup/launch/nav.launch.py:launch_setup`
7. If the scan is older than source_timeout (1 s), treat the sensor as missing and stop the robot. `ros2_ws/src/amr_bringup/launch/nav.launch.py:launch_setup`

## 4. Parameters and decisions

- Zone distances 1.5 m (slow) and 0.5 m (stop), and the zone shape: from decisions.yaml, Karthik's P2-3 decision. Not in this file.
- slowdown_ratio 0.4: coder default (the speed inside the slow zone is 40 percent of the command).
- min_points 4, min_height 0.15 m, max_height 2.0 m, source_timeout 1.0 s, stop_pub_timeout 2.0 s, transform_tolerance 0.2 s: coder defaults from the Nav2 Collision Monitor documentation.
- Node name collision_monitor and the section name collision_monitor must match; nav.launch.py starts the node with that name.

## 5. What breaks

- min_height too low (for example 0.0): the floor's own returns count as obstacles, so the robot stops on flat ground.
- max_height too low (for example 0.5): a shelf edge at 1 m is missed, so the robot drives into it.
- min_points too low (1): one stray laser return stops the robot; too high (30): a small box at 0.5 m is never seen.
- source_timeout too long (10 s): the robot keeps driving after the laser has died. Too short (0.05 s): the robot stops on every small delay.
- cmd_vel_smoothed topic name wrong: the monitor waits for a command that never comes, and the robot does not move at all.
- slowdown_ratio 1.0: the slow zone does nothing visible.

## 6. Diagram

```mermaid
flowchart LR
    V[cmd_vel_smoothed] --> M[Collision Monitor]
    S[scan] --> M
    M --> Z{zone hit?}
    Z -->|stop zone| X[speed zero]
    Z -->|slow zone| Y[speed times 0.4]
    Z -->|none| W[speed unchanged]
    X --> O[cmd_vel]
    Y --> O
    W --> O
```
