# Algorithm card: test_sim_planner.py

## 1. Purpose

Checks the simulation, the workload generator, the planner's sweep and the output contract, so the demo numbers rest on tested code.

## 2. Inputs and outputs

- Input: the demo decisions file, with small overrides (fewer seeds, fewer chargers) to keep tests fast.
- Output: pass or fail for each test; the whole file runs in about one second.

## 3. Algorithm

1. Check that the same seed gives the same tasks and a different seed does not. `test_sim_planner.py:test_make_tasks_is_repeatable_and_seed_dependent`
2. Check the task count is near 240 per hour for 8 hours (1920), within 15 %. `test_sim_planner.py:test_make_tasks_count_is_near_the_arrival_rate`
3. Check that a light load with no charging limit finishes almost every task. `test_sim_planner.py:test_light_load_with_infinite_battery_completes_almost_everything`
4. Check the counts of one run are consistent. `test_sim_planner.py:test_each_run_reports_consistent_counts`
5. Check that more chargers do not increase loss for the threshold policy (1 charger against 4). `test_sim_planner.py:test_more_chargers_do_not_increase_loss_for_threshold`
6. Check the result matches the schema, and that a met recommendation is within tolerance. `test_sim_planner.py:test_plan_output_matches_the_contract_schema`, `test_sim_planner.py:test_recommendation_is_consistent_with_tolerance`
7. Check the HTML report contains the chart and title. `test_sim_planner.py:test_report_html_contains_the_recommendation`

## 4. Parameters and decisions

- The count tolerance (15 %) and the one-task slack in test 3 are test choices, not model values.
- Test 5 uses 2 seeds; with 5 seeds the monotone result is expected but not guaranteed by the model.

## 5. What breaks

- Test 5 can fail on a seed change: loss is a mean over few seeds and charging order is not monotone in theory. If it fails, report the curve rather than loosen the test.
- A broken event order usually shows as test 3 failing: tasks never finish with no charging.

## 6. Diagram

```mermaid
flowchart LR
    A[demo decisions] --> B[small overrides]
    B --> C[simulation and planner]
    C --> D[counts and curves]
    D --> E{checks}
    E --> F[pass or fail]
```
