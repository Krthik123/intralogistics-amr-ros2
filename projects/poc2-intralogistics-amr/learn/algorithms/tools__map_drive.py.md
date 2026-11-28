# Algorithm card: tools/map_drive.py

## 1. Purpose

Drive the robot through a fixed list of waypoints so slam_toolbox can map the south and centre aisles (block P2-2). It is a closed-loop driver: it steers on the EKF's pose estimate, not on time, so wheel slip does not send it off course.

## 2. Inputs and outputs

- Input: `/odometry/filtered` (nav_msgs/Odometry from the EKF): position x, y and heading (yaw).
- Output: `/cmd_vel` (geometry_msgs/Twist): forward speed and turn rate for the diff-drive plugin. Prints each waypoint and the final pose.
- Waypoints are in the `odom` frame: the robot spawns at world (0, -4) facing +x, so odom (x, y) = world (x, y + 4).
- Units: metres, radians, metres per second, radians per second.

## 3. Algorithm

1. Start a ROS 2 node, subscribe to `/odometry/filtered`, create the `/cmd_vel` publisher. `tools/map_drive.py:MapDrive.__init__`
2. On each pose message, store x, y and yaw. Yaw comes from the quaternion (the 4-number rotation format ROS uses): for a robot that only turns about the vertical axis, yaw = 2 * atan2(z, w). `tools/map_drive.py:MapDrive.on_odom`
3. Wait until the first pose arrives. `tools/map_drive.py:main`
4. For each waypoint, loop at about 20 Hz: spin once to take in new poses, then take one control step. `tools/map_drive.py:main`
5. Control step: compute the distance to the goal. Below 0.15 m, publish zero speed and report the goal reached. `tools/map_drive.py:MapDrive.step`
6. Otherwise compute the heading error (direction to the goal minus current yaw, wrapped into -pi..pi with atan2 of sin and cos, so the robot never turns the long way round). Turn rate = 1.5 x error, clipped to +-0.3 rad/s. `tools/map_drive.py:MapDrive.step`
7. Drive forward only when the heading is nearly right (error below 0.08 rad), or roughly right (below 0.4 rad) while still more than 0.5 m away. Forward speed = 0.6 x distance, capped at 0.25 m/s, so it slows on arrival. Else turn in place. `tools/map_drive.py:MapDrive.step`
8. After the last waypoint, publish a zero command (stop), print the final pose, shut down. `tools/map_drive.py:main`

This is a proportional controller (P controller: the command grows in proportion to the error) with a turn-first rule.

## 4. Parameters and decisions

- `WAYPOINTS`: south aisle east, back west, through the gap at world x = 1 to the centre aisle, east, west, home. Coder choice for the mapping run.
- `LINEAR` 0.25 m/s, `ANGULAR` 0.3 rad/s: slow on purpose; fast spins break slam_toolbox's scan matching. Coder default, tuned on the PC.
- `REACHED` 0.15 m, `HEADING_OK` 0.08 rad, gains 1.5 and 0.6: coder defaults.
- Not a Karthik decision; it is a tool for the mapping gate, not part of the product.

## 5. What breaks

- EKF not running: no `/odometry/filtered`, the script waits forever at step 3.
- Turn rate raised to 1 rad/s or more: consecutive scans overlap too little, the map smears or breaks.
- A waypoint inside a shelf: the robot pushes into it and never gets within 0.15 m; the loop never ends (there is no timeout).
- Odometry drift: the waypoints are in `odom`, so a drifting pose sends the robot to the wrong place in the world (the caster fix keeps this to about 3 cm).
- Nav2 or anything else also publishing on `/cmd_vel`: the two commands fight.

## 6. Diagram

```mermaid
flowchart LR
    A[/odometry/filtered] --> B[store x, y, yaw]
    B --> C{distance under 0.15 m?}
    C -->|yes| D[stop, next waypoint]
    C -->|no| E[heading error, wrapped]
    E --> F[turn rate = 1.5 x error, max 0.3]
    E --> G{heading close enough?}
    G -->|yes| H[forward = 0.6 x distance, max 0.25]
    G -->|no| I[turn in place]
    F --> J[/cmd_vel]
    H --> J
    I --> J
```
