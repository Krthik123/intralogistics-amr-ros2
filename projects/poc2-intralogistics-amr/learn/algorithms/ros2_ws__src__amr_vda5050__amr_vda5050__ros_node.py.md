# Algorithm card: ros2_ws/src/amr_vda5050/amr_vda5050/ros_node.py

## 1. Purpose

The ROS 2 program that connects the bridge to the robot: it reads the pose and battery from ROS, sends each station to Nav2 one at a time, and reports the results back to the bridge.

## 2. Inputs and outputs

- Input from ROS: `/amcl_pose` (PoseWithCovarianceStamped, position in metres, orientation as a quaternion in the map frame); `/battery_state` (BatteryState, percentage 0 to 1 or NaN).
- Input from MQTT (through the bridge): stations with x and y in metres and theta in radians.
- Output to Nav2: one PoseStamped in frame "map" per station, through `BasicNavigator.goToPose`; cancel requests through `cancelTask`.
- Output to the bridge: pose (metres, radians, localized flag), battery (percent 0 to 100), goal reached or failed, driving yes or no.
- Loop timing: one pass every 0.1 seconds (POLL_S); the state is published every state_interval_s seconds.

## 3. Algorithm

1. Start the ROS node named "vda5050_bridge" through the Nav2 navigator, which is also a ROS node. Subscribe to the pose and battery topics on it, so a single node spins everything. `ros2_ws/src/amr_vda5050/amr_vda5050/ros_node.py:AmrVdaNode.__init__`
2. Show a "no battery reading yet" warning until the first battery message arrives, so the fleet never reads an invented charge level. `ros2_ws/src/amr_vda5050/amr_vda5050/ros_node.py:AmrVdaNode.__init__`
3. Convert the AMCL pose: take the heading (yaw) from the quaternion with the standard formula atan2(2(wz + xy), 1 - 2(y² + z²)). Mark the pose localized; AMCL only publishes once it has an estimate. `ros2_ws/src/amr_vda5050/amr_vda5050/ros_node.py:yaw_from_quaternion`
4. Convert the battery: the driver's 0 to 1 fraction becomes percent. A NaN or negative value is a missing reading, which sets the warning and leaves the old value alone. `ros2_ws/src/amr_vda5050/amr_vda5050/ros_node.py:AmrVdaNode._on_battery`
5. Turn a station into a stamped goal in frame "map", with the heading as a quaternion that has only z and w set (a turn about the vertical axis). `ros2_ws/src/amr_vda5050/amr_vda5050/ros_node.py:quaternion_from_yaw`, `ros2_ws/src/amr_vda5050/amr_vda5050/ros_node.py:AmrVdaNode._goal_pose`
6. Each pass first handles cancel and pause requests: cancel the Nav2 task, forget the active station, and set driving to false. After a pause, the bridge hands the same station out again on stopPause, so step 7 sends it to Nav2 once more and the robot resumes. `ros2_ws/src/amr_vda5050/amr_vda5050/ros_node.py:AmrVdaNode._step`
7. When idle, ask the bridge for the next station and send it to Nav2. `goToPose` returns once Nav2 accepts the goal, not when the robot arrives. `ros2_ws/src/amr_vda5050/amr_vda5050/ros_node.py:AmrVdaNode._step`
8. While a goal runs, ask Nav2 whether the task is complete. When it is, read the result: success reports the station reached, anything else reports a failed goal with Nav2's result text. `ros2_ws/src/amr_vda5050/amr_vda5050/ros_node.py:AmrVdaNode._step`
9. Every pass spins ROS once for 0.1 seconds (so callbacks run), then publishes state when the interval has passed. `ros2_ws/src/amr_vda5050/amr_vda5050/ros_node.py:AmrVdaNode.run`
10. Print the package version so the log shows which build runs, start the MQTT link before the loop, and stop it and destroy the node on exit, including Ctrl+C. `ros2_ws/src/amr_vda5050/amr_vda5050/ros_node.py:main`

## 4. Parameters and decisions

- POLL_S 0.1 seconds: the loop speed. Faster uses more CPU; slower reacts to a cancel later.
- POSE_TOPIC `/amcl_pose`, BATTERY_TOPIC `/battery_state`: the default names in the Nav2 and TurtleBot 4 simulation; check them on the PC with `ros2 topic list` (untested here).
- state_interval_s: from `decisions.yaml` through `config.py`.
- Retries: none here. Karthik's retry rule (p2_4_mission_retry_rule) belongs to the mission node.

## 5. What breaks

- AMCL not localized (kidnapped robot, no initial pose): the pose reported is wrong, so the robot reports a position where it is not; the fleet and the dashboard both believe it.
- A sign error in the yaw formula: every station is approached with the robot turned the wrong way; the goal may fail at the final heading.
- A battery message with percentage 0 to 100 (wrong scale): the reported charge is 100 times too high, and the fleet thinks the robot never needs to charge.
- goToPose called twice before the first finishes: Nav2 cancels the first and the bridge would report the wrong station.
- The loop blocked by a long call: cancel and state publish are late; the fleet sees a robot that keeps moving after a stop.
- startPause checked after the goal result instead of before: a goal cancelled by the pause would be read as a failure and the order would end with a CRITICAL error. The pause check comes first in `_step`.
- (Before 2026-11-29, Q26: stopPause stopped the robot and nothing resumed it; the bridge now follows VDA 5050 3.0.0, startPause pauses and stopPause resumes.)

## 6. Diagram

```mermaid
flowchart LR
    A[Pose and battery topics] --> B[AmrVdaNode callbacks]
    B --> C[VdaBridge]
    C -->|next station| D[goToPose to Nav2]
    D --> E[isTaskComplete poll]
    E -->|succeeded| F[on_goal_reached]
    E -->|failed| G[on_goal_failed]
    C -->|state every interval| H[MQTT link]
```
