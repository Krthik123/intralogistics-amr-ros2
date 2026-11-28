# Algorithm card: contracts/decisions.yaml

## 1. Purpose

The one place every tunable of the planner is set, with its unit, its source and a plain-English reason, so a founder can see which numbers are inputs and which are guesses.

## 2. Inputs and outputs

- Input: YAML with sections fleet, battery, dock, policy, workload and planner. Each entry has value, unit, source and comment.
- Output (through the code): a flat dictionary "section.key" to value, built by charger_planner/cli.py:load_decisions.

## 3. Algorithm

1. Each section groups one part of the model: the fleet, the battery, the dock, the policies, the workload and the planner. The file is read as data only. `charger_planner/cli.py:load_decisions`
2. Every entry must have a value; the loader stops if one is missing. `charger_planner/cli.py:load_decisions`
3. The battery values feed one Battery object for every run. `charger_planner/planner.py:_battery`
4. The policy values feed the PolicyParams object, including the window start list. `charger_planner/planner.py:_params`
5. The dock and workload values make each Scenario. `charger_planner/planner.py:_scenario`
6. The planner tolerance decides the recommendation. `charger_planner/planner.py:plan`

## 4. Parameters and decisions

- source "user input": a number a site or the founder must supply. Demo values only, not measured.
- source "assumption": a coder default with no source yet. Replace before any claim is made.
- The file has no external data; the synthetic arrivals are generated from the seed, not read from a file.

## 5. What breaks

- An assumption presented as a fact: the result is only as good as the battery and charger numbers. The report notes that values are inputs or assumptions.
- Knee and taper values from a different chemistry: charge times, and so the charger count, shift.
- Tolerance set without the business: the recommended count is a number, not a decision until the founder sets it.

## 6. Diagram

```mermaid
flowchart LR
    A[decisions.yaml] --> B[load_decisions]
    B --> C[Battery]
    B --> D[Dock]
    B --> E[PolicyParams]
    B --> F[Workload]
    C --> G[plan]
    D --> G
    E --> G
    F --> G
    B --> H[tolerance]
    H --> G
```
