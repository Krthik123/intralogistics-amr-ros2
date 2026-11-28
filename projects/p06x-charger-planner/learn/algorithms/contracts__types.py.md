# Algorithm card: contracts/types.py

## 1. Purpose

Names every input and result of the planner, with its unit in the field name or comment. This is a convention that tells the reader the unit; nothing checks it, so a value in the wrong unit still runs (see What breaks).

## 2. Inputs and outputs

- Inputs: none at run time. The classes are filled from contracts/decisions.yaml by charger_planner/planner.py.
- Outputs: frozen dataclasses Battery, Dock, PolicyParams, Workload, Scenario and RunResult; the POLICIES tuple.

## 3. Algorithm

1. Battery holds the physical values of one robot battery: capacity in watt-hours, draw in watts, charge levels as fractions. `contracts/types.py:Battery`
2. Dock holds the charger count, charger power in watts and the one-way trip time in seconds. `contracts/types.py:Dock`
3. PolicyParams holds the thresholds of each policy and the scheduled window times in seconds. `contracts/types.py:PolicyParams`
4. Workload holds the fleet size, arrival rate in tasks per hour, mean task seconds, horizon seconds and seed. `contracts/types.py:Workload`
5. Scenario bundles one policy with the four parts above and the baseline flag. `contracts/types.py:Scenario`
6. RunResult is what one simulation returns. `contracts/types.py:RunResult`

## 4. Parameters and decisions

- The field names carry the unit, for example capacity_wh and mean_task_s. This is a project rule.
- Frozen dataclasses: a scenario cannot change once built, so a run cannot alter the next run.

## 5. What breaks

- A value in the wrong unit (for example minutes for seconds) gives a plausible but wrong answer; the decisions file states the unit beside each value to prevent it.
- A new policy name not added to POLICIES is caught by the policy functions, which raise an error.

## 6. Diagram

```mermaid
flowchart TD
    A[Scenario] --> B[Battery]
    A --> C[Dock]
    A --> D[PolicyParams]
    A --> E[Workload]
    F[run] --> G[RunResult]
    A --> F
```
