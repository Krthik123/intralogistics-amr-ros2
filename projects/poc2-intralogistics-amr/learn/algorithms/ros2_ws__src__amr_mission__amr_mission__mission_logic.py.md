# Algorithm card: ros2_ws/src/amr_mission/amr_mission/mission_logic.py

## 1. Purpose

The mission's brain without ROS: it decides, after each Nav2 result, whether to move on, try the same place again, skip it, or stop the whole mission, and it keeps the record of every attempt.

## 2. Inputs and outputs

Inputs:
- one Nav2 result per goal: an outcome (succeeded, failed, canceled, unknown) and a docking error code (0 when none, 901 to 999 from DockRobot).
- the retry rule from `projects/poc-shared/contracts/decisions.yaml`, key `p2_4_mission_retry_rule`: `max_retries` (a count, 0 or more) and `after_last_retry` (abort_and_report or skip_station).
- the station and dock settings from `ros2_ws/src/amr_mission/config/mission.yaml`: x and y in metres, yaw in radians, map frame.

Outputs:
- an action for each result: next, retry, skip or abort (an enum, `Action`).
- the goal to send now (`pick_up`, `drop_off` or `dock`), or None when the mission has ended.
- a plain dict report: final state (done or failed), goals completed, goals skipped, every attempt with its outcome and error code, and the dock errors.
- helper numbers: a distance in metres between the robot and the dock, and a quaternion (z, w) for a yaw in radians.

## 3. Algorithm

1. Hold the mission as a small state machine: an index into the goal list (pick_up, drop_off, dock), a count of retries already used on the current goal, and a state of running, done or failed. A mission with no goals is refused when it is made. `ros2_ws/src/amr_mission/amr_mission/mission_logic.py:Mission`
2. Offer the goal at the index as the one to send next, and stop offering goals once the state is not running. `ros2_ws/src/amr_mission/amr_mission/mission_logic.py:Mission.current_goal`
3. Give the attempt number as retries used plus one, so the first try is attempt 1 and the first retry is attempt 2. `ros2_ws/src/amr_mission/amr_mission/mission_logic.py:Mission.attempt`
4. On each result, first write it to the event list with its attempt number and error code, so nothing is lost even when the mission stops. `ros2_ws/src/amr_mission/amr_mission/mission_logic.py:Mission.record`
5. A success moves the index forward by one and resets the retry count to zero, so every goal gets its own full budget of retries. If the index passes the last goal, the state becomes done. `ros2_ws/src/amr_mission/amr_mission/mission_logic.py:Mission._move_on`
6. A cancel stops at once and is never retried, because someone chose to stop the robot. `ros2_ws/src/amr_mission/amr_mission/mission_logic.py:Mission.record`
7. A failure or unknown result uses the retry rule. While retries used is below max_retries, add one to the count and return retry, so the same goal is sent again: with max_retries 2 that is three tries in total. `ros2_ws/src/amr_mission/amr_mission/mission_logic.py:Mission.record`
8. When no retries are left and the rule is skip_station, add the goal to the skipped list and move on as if it had succeeded, but without marking it completed. If the skipped goal was the dock, the mission ends as done with the dock listed as skipped. `ros2_ws/src/amr_mission/amr_mission/mission_logic.py:Mission.record`
9. When no retries are left and the rule is abort_and_report, set the state to failed and return abort. The runner then stops the cycle and reports. `ros2_ws/src/amr_mission/amr_mission/mission_logic.py:Mission._fail`
10. Build the report: copy each event into a plain dict, and list the dock events that did not succeed, which is how a docking failure is logged with its error code. `ros2_ws/src/amr_mission/amr_mission/mission_logic.py:Mission.report`
11. Read decision P2-4 from the shared decisions file and check it: max_retries must not be negative and after_last_retry must be one of the two allowed words. `ros2_ws/src/amr_mission/amr_mission/mission_logic.py:load_mission_rules`
12. If no start folder is given and the `POC_DECISIONS` environment variable is set (docker-compose sets it to `/contracts/decisions.yaml`, because the container mounts only `ros2_ws`), use that path. Otherwise walk up from the start folder (default: the current folder) until the shared decisions file is found, so the same code works from the source tree and from an install. `ros2_ws/src/amr_mission/amr_mission/mission_logic.py:find_decisions_file`
13. Read the mission config: every station must exist, and cycles must be at least 1. `ros2_ws/src/amr_mission/amr_mission/mission_logic.py:load_mission_config`
14. Read the x and y of the named dock from the docking file, so the position error can be measured against the same point Nav2 docks to. `ros2_ws/src/amr_mission/amr_mission/mission_logic.py:load_dock_xy`
15. Turn a yaw angle into a quaternion's z and w parts: a turn about the vertical axis by angle yaw is z = sin(yaw/2), w = cos(yaw/2). `ros2_ws/src/amr_mission/amr_mission/mission_logic.py:yaw_to_quaternion`
16. Measure the straight-line distance in the floor plane (Pythagoras on x and y) between the robot and the dock. `ros2_ws/src/amr_mission/amr_mission/mission_logic.py:pose_error_m`

## 4. Parameters and decisions

- `max_retries` (count, default from decision P2-4 in decisions.yaml, currently 2): retries of one goal after its first failure. Set by Karthik's decision block P2-4. Total tries per goal = 1 + max_retries.
- `after_last_retry` (one of abort_and_report or skip_station, currently abort_and_report): what to do when the retries are used up. Set by Karthik in block P2-4.
- `GOAL_SEQUENCE` (pick_up, drop_off, dock): the order of the mission. Set by the plan (P2-4), not a decision.
- `RETRY_KEY`, `AFTER_LAST_RETRY_CHOICES`, `STATION_GOALS`: names that must match decisions.yaml and the mission config. Set by the coder.
- `cycles`, `dock_id`, the station poses: in config/mission.yaml. Placeholders until the depot map exists (P2-2).
- Yaw and error units: radians and metres, fixed by the Nav2 interfaces.

## 5. What breaks

- max_retries set too high (say 10): a robot that cannot reach a shelf keeps driving to it again and again and drains its battery before it reports.
- max_retries 0: one bad wheel slip ends the whole run, so the robot reports failures it could have recovered from.
- after_last_retry set to skip_station on the drop-off: the robot skips a tote and arrives at the dock with a load it did not deliver. The report shows it under skipped; read that before trusting the run.
- Forgetting to reset the retry count between goals: a robot that struggled at pick-up would have no tries left at drop-off, and the mission would abort for no physical reason.
- Treating cancel as a failure to retry: the robot would drive again right after someone pressed stop, which is a safety problem.
- A station written with `.nan` or `.inf`: Nav2 would get a NaN goal pose. `load_mission_config` refuses it (Q28 seeded probe, pinned in `tests/test_robustness_seeded.py`).
- A yaw given in degrees instead of radians: the station is approached at the wrong heading, and the robot may not fit the dock.
- The dock pose here differs from the one in docking.yaml: the logged position error looks large even when the dock worked, so the error number cannot be trusted.

## 6. Diagram

```mermaid
flowchart TD
    R[Nav2 result] --> C{outcome}
    C -->|succeeded| N[next goal]
    C -->|canceled| A[abort]
    C -->|failed or unknown| T{retries left?}
    T -->|yes| Y[retry same goal]
    T -->|no| P{after_last_retry}
    P -->|skip_station| S[skip goal, next]
    P -->|abort_and_report| A
    N --> D{goal list done?}
    S --> D
    D -->|yes| OK[state done]
    D -->|no| G[send next goal]
    A --> F[state failed, report]
```
