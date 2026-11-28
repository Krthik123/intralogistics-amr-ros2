# Algorithm card: charger_planner/planner.py

## 1. Purpose

Runs every policy at every charger count over several seeds, measures how much throughput charging costs, and recommends the smallest dock that stays within the loss tolerance.

## 2. Inputs and outputs

- plan: the flattened decisions dictionary (section.key to value); returns the result dictionary defined in contracts/output.schema.json: baseline mean completed tasks, one curve row per policy and charger count, and a recommendation.
- Units: loss in percent of baseline tasks; utilisation as a fraction; queue wait in seconds; state of charge as a percent in the report.

## 3. Algorithm

1. Build the Battery, PolicyParams and per-run Scenario objects from the decisions. `charger_planner/planner.py:_battery`, `charger_planner/planner.py:_params`, `charger_planner/planner.py:_scenario`
2. Run the baseline once per seed with an infinite battery; it does not depend on charger count. `charger_planner/planner.py:plan`
3. For each policy and each charger count from 1 to max_chargers, run every seed on the same tasks. `charger_planner/planner.py:plan`
4. Loss per seed is baseline minus policy completed tasks, divided by baseline, in percent. `charger_planner/planner.py:_loss_pct`
5. For each policy, the smallest charger count whose mean loss is at or under the tolerance is that policy's answer. `charger_planner/planner.py:plan`
6. The overall recommendation is the policy with the smallest charger count, ties broken by lower loss. If no count meets the tolerance, the row with the lowest loss at any count is reported (fewer chargers on a tie) and flagged as not met; loss is not always lower with one more charger. `charger_planner/planner.py:plan`

## 4. Parameters and decisions

- planner.loss_tolerance_pct (2.0 %): user input, the business tolerance for lost throughput.
- dock.max_chargers (8): user input, the largest count tested.
- workload.replications (5): assumption, seeds averaged.
- All other values pass through from contracts/decisions.yaml.

## 5. What breaks

- Too few seeds: the mean moves a lot between seeds, so a count can look met by luck. The curves include min and max so this shows.
- Tolerance too loose: a dock that loses 2 % of tasks may be too small for a warehouse that loses money on each one.
- Baseline finishes zero tasks: loss is set to zero to avoid dividing by zero, which would hide a broken scenario.
- Max chargers too low: the recommendation can be "not met" even though a larger dock would work; the report says so.

## 6. Diagram

```mermaid
flowchart TD
    A[decisions] --> B[baseline runs per seed]
    A --> C[policy x chargers x seed runs]
    B --> D[loss percent per seed]
    C --> D
    D --> E[mean loss per curve]
    E --> F{loss at or under tolerance?}
    F -->|yes| G[smallest count per policy]
    F -->|no| H[next count]
    G --> I[recommendation]
```
