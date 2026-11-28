# Algorithm card: ros2_ws/src/amr_mission/test/test_mission_logic.py

## 1. Purpose

Proves the mission's retry, skip, abort and docking-error rules with scripted fake Nav2 results, in plain Python and without ROS, so the logic is checked before anything drives.

## 2. Inputs and outputs

Inputs:
- a scripted list of (outcome, error code) pairs, one per goal attempt, written inside each test.
- the real `projects/poc-shared/contracts/decisions.yaml` and the real `ros2_ws/src/amr_bringup/config/docking.yaml`.
- small YAML files written into a temporary folder for the bad-input cases.

Outputs:
- pass or fail for each of 22 tests, printed by pytest, with the failing assertion if any.
- no files left behind except pytest's own cache.

## 3. Algorithm

1. Put the package folder on the import path so `amr_mission` loads with no ROS installed. `ros2_ws/src/amr_mission/test/test_mission_logic.py:fail` is the helper; the path set-up runs at import time at the top of this file.
2. Play Nav2: for each goal the state machine offers, pop the next scripted result, record it, and note the goal sent. Stop when the machine has no goal left, or fail the test if the script runs out first. `ros2_ws/src/amr_mission/test/test_mission_logic.py:drive`
3. Check the happy path: three successes visit pick_up, drop_off and dock in order and end as done. `ros2_ws/src/amr_mission/test/test_mission_logic.py:test_happy_path_visits_every_goal_in_order`
4. Check the retry budget: two failures then a success on one goal gives three attempts, numbered 1, 2, 3. `ros2_ws/src/amr_mission/test/test_mission_logic.py:test_two_retries_then_success_on_the_same_goal`
5. Check that the retry count resets for the next goal, so a retry at pick-up does not use up drop-off's budget. `ros2_ws/src/amr_mission/test/test_mission_logic.py:test_retry_budget_resets_for_the_next_goal`
6. Check abort: after the last retry fails with abort_and_report, the mission stops at once with three events. `ros2_ws/src/amr_mission/test/test_mission_logic.py:test_abort_after_last_retry_when_rule_is_abort_and_report`
7. Check skip: with skip_station, the failing drop-off is listed as skipped and the mission still reaches the dock. `ros2_ws/src/amr_mission/test/test_mission_logic.py:test_skip_station_rule_moves_on_and_marks_the_goal_skipped`
8. Check that a skipped dock ends the mission as done with dock listed as skipped. `ros2_ws/src/amr_mission/test/test_mission_logic.py:test_skipping_the_dock_finishes_the_mission_as_done_with_dock_listed_as_skipped`
9. Check that docking failures keep their error codes (906, 905, 906) and attempt numbers in the report. `ros2_ws/src/amr_mission/test/test_mission_logic.py:test_docking_failure_is_logged_with_its_error_code`
10. Check that a cancel stops at once with one event and no retry. `ros2_ws/src/amr_mission/test/test_mission_logic.py:test_canceled_goal_stops_at_once_without_retry`
11. Check that unknown results use the retry rule like failures. `ros2_ws/src/amr_mission/test/test_mission_logic.py:test_unknown_outcome_counts_as_a_failure_and_uses_the_retry_rule`
12. Check that max_retries 0 means exactly one attempt. `ros2_ws/src/amr_mission/test/test_mission_logic.py:test_zero_retries_means_one_attempt_only`
13. Check that recording after the end raises an error rather than silently changing a finished mission. `ros2_ws/src/amr_mission/test/test_mission_logic.py:test_recording_after_the_mission_ended_is_an_error`
14. Check that bad rule values are refused: an unknown word, and a negative retry count. `ros2_ws/src/amr_mission/test/test_mission_logic.py:test_bad_after_last_retry_value_is_rejected`
15. Check that the real shared decisions file gives max_retries 2 and abort_and_report, so the tests fail if someone changes decision P2-4 without knowing. `ros2_ws/src/amr_mission/test/test_mission_logic.py:test_retry_rule_is_read_from_the_shared_decisions_file`
16. Check the upward search from the test folder finds the shared decisions file, and that a folder with none raises a clear error. `ros2_ws/src/amr_mission/test/test_mission_logic.py:test_find_decisions_file_searches_upward_from_a_folder` (skipped inside Docker, where only `ros2_ws` is mounted and the repo above it does not exist)
16b. Check that `POC_DECISIONS` wins when no folder is given, and that an explicit folder still means an upward search. `ros2_ws/src/amr_mission/test/test_mission_logic.py:test_poc_decisions_variable_wins_when_no_folder_is_given`
17. Check that the mission config loads, and that zero cycles is refused. `ros2_ws/src/amr_mission/test/test_mission_logic.py:test_mission_config_loads_and_rejects_zero_cycles`
18. Check that the dock position reads from docking.yaml and an unknown dock name is refused. `ros2_ws/src/amr_mission/test/test_mission_logic.py:test_unknown_dock_id_is_rejected`
19. Check the distance maths: a 3-4 offset is 5 metres, and the same point is 0. `ros2_ws/src/amr_mission/test/test_mission_logic.py:test_position_error_is_straight_line_distance`
20. Check the quaternion: yaw 0 gives (0, 1), and a quarter turn gives sine and cosine of 45 degrees, with unit length. `ros2_ws/src/amr_mission/test/test_mission_logic.py:test_yaw_to_quaternion_identity_and_quarter_turn`
21. Check the report lists every attempt in order, with an empty dock error list when the dock worked. `ros2_ws/src/amr_mission/test/test_mission_logic.py:test_report_lists_every_attempt_in_order`

## 4. Parameters and decisions

- `DECISIONS` and `DOCKING` paths: point at the real shared files, so the tests check the values the robot will use. Set by the coder.
- `ABORT_RULES` (max_retries 2, abort_and_report) and `SKIP_RULES` (max_retries 2, skip_station): fixed test cases. The real value is read from decisions.yaml in test 15, so a change to decision P2-4 must also update these cases.
- Error codes 905 and 906 in the scripts: copied from the DockRobot action's error list for the docking cases.

## 5. What breaks

- A test that passes a script too short: the drive helper fails with "script ran out", so a logic error is never hidden by a silent stop.
- A test that expects a retry count the rule does not give: this is what catches a retry budget that does not reset, a cancel that is retried, or an off-by-one in attempts.
- Changing decision P2-4 in decisions.yaml without changing the expected values: test 15 fails and tells Karthik the rule he set is different from the one the tests expect.
- Running the tests with a different Python that lacks PyYAML: the import fails before any test runs; install pyyaml.

## 6. Diagram

```mermaid
flowchart LR
    S[scripted results] --> D[drive: play Nav2]
    D --> M[Mission.record]
    M --> A[assertions on state, events, report]
    R[decisions.yaml] --> T[retry rule test]
    T --> A
```
