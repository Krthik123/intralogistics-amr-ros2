# Reading guide: `mission_logic.py` (the mission's brain)

File: `ros2_ws/src/amr_mission/amr_mission/mission_logic.py`, 243 lines. Written 2026-11-29 for a reading
session with Claude. Read it block by block in this order; each block says what the lines do in plain words and
what to ask yourself. Card: `learn/algorithms/ros2_ws__src__amr_mission__amr_mission__mission_logic.py.md`.

**Big picture first**: this file decides *what to do next* after Nav2 reports on one goal. It never talks to
ROS. `mission.py` is the "hands": it sends the goal, waits, and hands the result to this file.

```
 mission.py ── goal ──► Nav2 ── result ──► mission.py ── record(outcome) ──► Mission (this file) ── Action ──► mission.py
```

## Lines 1-7: the promise
The docstring says three things: no ROS imports (3), `mission.py` feeds results into `Mission.record()` (4), and
every tunable number comes from `decisions.yaml` and `mission.yaml`, "never from constants written here" (5-6).
Ask: why does keeping ROS out matter? (Answer: the tests run in plain Python in seconds, no simulator.)

## Lines 20-24: the fixed names
- 20 `GOAL_SEQUENCE = ("pick_up", "drop_off", "dock")`: the order of one cycle.
- 21 `RETRY_KEY = "p2_4_mission_retry_rule"`: the name of your decision block in `decisions.yaml`.
- 22 the only two allowed endings after the last retry: `abort_and_report` or `skip_station`.
- 23 where the decisions file lives, relative to the repo root.

## Lines 27-42: the two vocabularies
- `Outcome` (27-33): what Nav2 said. Four values; they mirror Nav2's `TaskResult` (28).
- `Action` (36-42): what the mission decided. NEXT, RETRY, SKIP, ABORT; the comment on each line says what the
  runner must do. Ask: why two separate lists? (Nav2's words vs our decision; the mapping between them is the logic.)

## Lines 45-58: `MissionRules`, checked on creation
Holds your P2-4 decision: `max_retries` and `after_last_retry`. `__post_init__` (52-58) refuses a negative retry
count or an unknown ending, so a typo in `decisions.yaml` stops the robot *before* it moves.
Today's values (`projects/poc-shared/contracts/decisions.yaml` 103-104): `max_retries: 2`, `after_last_retry: abort_and_report`.

## Lines 61-86: plain data holders
`Pose2D` (x, y, yaw in the map frame), `MissionConfig` (what `mission.yaml` holds), `MissionEvent` (one attempt:
goal, attempt number, outcome, Nav2 error code). `frozen=True` means they cannot change after creation.

## Lines 89-116: `Mission`, the state machine's memory
Fields 93-100: which goal we are on (`index`), retries spent on it (`retries_used`), overall `state`
(running / done / failed), and three logs (`completed`, `skipped`, `events`).
- `__post_init__` (102-106, Q28): a mission with no goals is refused; it used to start "running" with nothing to do.
- `current_goal` (109-111): the goal to send now, or `None` once finished.
- `attempt` (114-116): retries used + 1, so the first try is attempt 1.

## Lines 118-138: `record()`, the heart (read this one slowly)
1. 120-121: refuse to record after the mission ended (a bug guard).
2. 122-123: log the attempt.
3. 125-127: SUCCEEDED -> mark done, move on (NEXT).
4. 128-130: CANCELED -> fail at once. Comment 129: "A cancel is an operator's decision, so it is never retried."
5. 132-134: FAILED or UNKNOWN with retries left -> spend one, RETRY.
6. 135-137: no retries left and rule is `skip_station` -> log it skipped, move on (SKIP).
7. 138: otherwise ABORT.

Worked example with today's rule (2 retries, abort): pick_up fails, fails, fails -> RETRY, RETRY, ABORT. Three tries total.

## Lines 140-149: the two exits
`_move_on` (140-145) steps to the next goal, resets the retry count, and sets `done` after the last goal.
`_fail` (147-149) sets `failed` and returns ABORT.

## Lines 151-173: `report()`
A plain dictionary for the log: final state, done and skipped goals, every attempt, and `dock_errors` (159-163),
the failed dock attempts pulled out separately because docking precision is what gate P2-4 measures.

## Lines 176-223: loading the files
- `load_mission_rules` (176-183): reads the P2-4 block.
- `find_decisions_file` (186-203): the `POC_DECISIONS` environment variable wins (Docker sets it, 189-190);
  otherwise walk up the folders until `projects/poc-shared/contracts/decisions.yaml` is found.
- `load_mission_config` (206-223): reads the stations, refuses a missing `pick_up`/`drop_off` (217-219) or `cycles < 1` (221-222).

## Lines 226-243: three small helpers
- `load_dock_xy` (226-233): the charger's x, y from `docking.yaml`, refusing a dock name that is not listed.
- `yaw_to_quaternion` (236-238): Nav2 wants rotation as a quaternion; for a flat robot only z = sin(yaw/2), w = cos(yaw/2).
- `pose_error_m` (241-243): straight-line distance, used to measure how far from the dock the robot stopped.

## Explain it back in one breath
A list of three goals and a counter; each Nav2 result either moves the counter on, retries the same goal, skips
it or stops the mission, by the retry rule you wrote in `decisions.yaml`; everything is logged for the report.
