# Algorithm card: test_review_fixes.py

## 1. Purpose

Prove the ten CodeRabbit findings fixed in this copy on 2026-11-29 (POC2 backlog Q12) stay fixed: five simulator bugs, the planner's fallback, the recorded inputs, and three report and schema gaps. Each test uses a tiny hand-written scenario, so the expected number can be worked out by hand.

## 2. Inputs and outputs

- Input: `charger_planner/sim.py`, `planner.py`, `report.py`, `contracts/output.schema.json`, `contracts/decisions.yaml`.
- A test robot has a 100 Wh battery and draws 360 W, which is 0.1 Wh per second: 300 s costs 30 Wh.
- Output: 10 pytest results in under 1 s. Run with `.venv/bin/python -m pytest test_review_fixes.py` from this folder.

## 3. Algorithm

1. Replace the random task list with a fixed one, then run one scenario. `test_review_fixes.py:_run`
2. A robot at 50 Wh idles 300 s (20 Wh left) and must charge before a 30 Wh task instead of ending at -10 Wh. `test_review_fixes.py:test_a_task_is_judged_on_the_charge_left_after_idling`
3. A 120 Wh task (more than a 95 % charge minus the 10 % reserve can carry) is dropped and counted; the next task still runs; with no trip time and no drain the run still ends. `test_review_fixes.py:test_a_task_no_full_charge_can_carry_is_dropped_not_chased_forever`, `test_review_fixes.py:test_an_impossible_task_with_zero_trip_and_no_drain_ends`
4. A scheduled window opening with no task waiting sends a 50 % robot to charge. `test_review_fixes.py:test_a_scheduled_window_sends_a_low_idle_robot_to_charge_with_no_task_waiting`
5. With no tasks, 50 Wh drains to zero at 500 s, so 500 of 1000 s are spent at 0 %. `test_review_fixes.py:test_idle_drain_runs_to_the_end_of_the_shift`
6. Two robots, one charger: the second still waits 139 s at the 200 s end, and that wait is counted. `test_review_fixes.py:test_a_robot_still_queued_at_the_end_counts_its_wait`
7. With an impossible tolerance (-1 %) the recommendation is the lowest-loss row at any charger count, and the report names that count. `test_review_fixes.py:test_when_nothing_meets_the_tolerance_the_lowest_loss_row_is_recommended`
8. The window starts are in the recorded inputs, the result passes the schema, and the report prints them. `test_review_fixes.py:test_the_scheduled_window_starts_are_recorded_and_shown`
9. The schema refuses empty curves and a curve without its loss range. `test_review_fixes.py:test_the_schema_requires_curves_and_their_loss_range`
10. A result with no recommended policy renders a "No recommendation" page instead of crashing. `test_review_fixes.py:test_a_result_without_a_recommendation_still_renders`

## 4. Parameters and decisions

- The scenario numbers (100 Wh, 360 W, 1000 s) are test data chosen for easy arithmetic, not a robot.
- Planner tests use 1 seed and 4 chargers to stay fast; the logic does not depend on the count.

## 5. What breaks

- Removing the drain at the top of `_dispatch`: step 2 fails (the robot ends below zero).
- Removing the drop rule: step 3's second test never ends (it hung on the old code).
- What these tests do not prove: that the demo inputs give the same answer; `test_sim_planner.py` and the README rerun cover that.

## 6. Diagram

```mermaid
flowchart LR
    A[fixed task list] --> B[run_scenario]
    B --> C{hand-worked number?}
    D[small planner config] --> E[plan]
    E --> F[schema check]
    E --> G[build_html]
    C -->|yes| H[pass]
    F -->|valid| H
    G -->|text present| H
```
