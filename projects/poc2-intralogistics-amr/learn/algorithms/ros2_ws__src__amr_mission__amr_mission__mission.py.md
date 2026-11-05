# Algorithm card: ros2_ws/src/amr_mission/amr_mission/mission.py

## 1. Purpose

The ROS 2 node that makes the robot actually drive: it sends each goal to Nav2, waits for the answer, hands the answer to the mission state machine, and does what the machine says.

## 2. Inputs and outputs

Inputs:
- three node parameters (text paths): mission_config, docking_config and decisions_file (empty means search upward).
- Nav2 over ROS 2 actions: navigate-to-pose results (no error code) and DockRobot results (an error code from 901 to 999).
- the robot's position in the map frame from TF (`map` to `base_link`), in metres.

Outputs:
- goals sent to Nav2: a PoseStamped in the map frame (x and y in metres, a quaternion from yaw in radians) for pick_up and drop_off; a dock-by-name request for dock.
- log lines at info and error level, one per attempt, one per docking failure with its error code and name, and one per docked cycle with the position error in metres to three decimals.
- one JSON report per cycle on the log.
- a process exit code: 0 when every cycle finished, 1 when a cycle stopped.

## 3. Algorithm

1. Start ROS 2, create the navigator (a node that wraps the Nav2 actions), and declare the three path parameters. `ros2_ws/src/amr_mission/amr_mission/mission.py:main`
2. Load the mission config, the dock position and the retry rule, and fail early with a clear message if any file is wrong. `ros2_ws/src/amr_mission/amr_mission/mission_logic.py:load_mission_config`
3. Wait until Nav2 is fully active (its lifecycle nodes are up and localised), so no goal is sent into a half-started stack. `ros2_ws/src/amr_mission/amr_mission/mission.py:main`
4. Build the station goal: a pose with a frame, a stamp, x, y in metres and a quaternion from yaw in radians. `ros2_ws/src/amr_mission/amr_mission/mission.py:make_pose`
5. Send the goal: a station goes to Nav2's navigate-to-pose action, the dock goes to the docking server by its name. A rejected request counts as a failed attempt. `ros2_ws/src/amr_mission/amr_mission/mission.py:MissionRunner._send`
6. Poll the running task about ten times a second until it ends, then turn Nav2's status into the mission's outcome and read the docking error code when the goal did not succeed. `ros2_ws/src/amr_mission/amr_mission/mission.py:wait_for_outcome`
7. Loop: take the goal the state machine offers, send it, wait, and record the result, until the machine has no goal left. Each attempt is logged with its number and the action taken. `ros2_ws/src/amr_mission/amr_mission/mission.py:MissionRunner.run_cycle`
8. After a failed dock attempt, log the error code and its name from the action's list, so the docking failure is visible in the log. `ros2_ws/src/amr_mission/amr_mission/mission.py:MissionRunner._log_dock`
9. After a successful dock, read the robot's position from TF and compute the straight-line distance to the dock point in metres. If TF has no transform yet, say the error was not measured rather than guessing. `ros2_ws/src/amr_mission/amr_mission/mission.py:measure_dock_error`
10. Run the cycles one after another; stop the whole run at the first cycle that does not end as done, keep its report, and return exit code 1. `ros2_ws/src/amr_mission/amr_mission/mission.py:main`
11. Always tear down the node and shut ROS 2 down, even when a file is missing or the run is interrupted. `ros2_ws/src/amr_mission/amr_mission/mission.py:main`

## 4. Parameters and decisions

- `mission_config`, `docking_config`, `decisions_file`: file paths passed as node parameters, set in the launch file (block P2-4). Empty decisions_file means search upward for the shared file.
- `POLL_SECONDS` (0.1 s): how often the node asks Nav2 whether the task has finished. Coder's choice: fast enough for a human, light on the CPU.
- `TASK_TO_OUTCOME`: maps Nav2's task statuses to the mission's four outcomes. Fixed by Nav2 (nav2_simple_commander TaskResult).
- `DOCK_ERROR_NAMES`: names for codes 901 to 999 from DockRobot.action. Fixed by the action definition.
- The retry rule and cycle count: decisions.yaml (P2-4) and config/mission.yaml. Not set in this file.

## 5. What breaks

- Sending a goal before Nav2 is active: the first goal is refused, and it looks like a failed attempt even though nothing was wrong with the floor.
- POLL_SECONDS too long (say 5 s): the node reacts late and the robot idles at a station after it has arrived.
- A station pose with the wrong frame or units (for example, a map pose sent as odom): the robot drives to the wrong spot and reports success because Nav2 accepted the goal.
- TF missing (localisation lost): the dock position error reads as not measured, not as zero, so a lost localisation does not look like a perfect dock.
- Reading error_code from a navigation result: those results have no such field, so the code falls back to 0 and no docking error is shown for a navigation failure.
- Stopping the node while a goal is running: the goal keeps going in Nav2 with no owner until its own timeout ends it.

## 6. Diagram

```mermaid
sequenceDiagram
    participant M as mission.py
    participant S as mission_logic
    participant N as Nav2
    M->>S: current_goal
    S-->>M: pick_up
    M->>N: goToPose (PoseStamped)
    N-->>M: result (succeeded or failed)
    M->>S: record(outcome, error_code)
    S-->>M: action (next, retry, skip, abort)
    M->>N: dock by ID (when goal is dock)
```
