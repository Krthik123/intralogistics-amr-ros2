# Algorithm card: contracts/output.schema.json

## 1. Purpose

The contract for the result file: which fields exist, their types, and their allowed ranges, so a change to the planner that breaks the report or a downstream reader is caught before a file is written.

## 2. Inputs and outputs

- Input: a result dictionary from planner.plan.
- Output: a pass or a validation error, raised in charger_planner/cli.py:main before any file is written.

## 3. Algorithm

1. The schema version is fixed at 1.0, so a reader can tell which fields to expect. `charger_planner/cli.py:main`
2. Top-level fields are inputs (numbers only), the baseline mean, the curves, the recommendation and the notes. `charger_planner/planner.py:plan`
3. Each curve row has a policy from a fixed list, an integer charger count of at least 1, and loss values in percent. `charger_planner/planner.py:plan`
4. Utilisation is limited to 0 to 1, and state of charge to 0 to 1. `charger_planner/planner.py:plan`
5. The recommendation may hold null when no count meets the tolerance, and the flag says so. `charger_planner/planner.py:plan`
6. The tests run the same check on a small plan. `test_sim_planner.py:test_plan_output_matches_the_contract_schema`

## 4. Parameters and decisions

- The schema encodes no tunable value; it only states the shape.
- Loss is allowed to be negative because a policy can, by chance, complete more tasks than the baseline in one seed.

## 5. What breaks

- A loosened range hides a real fault, for example utilisation above 1 means the charger was counted twice.
- A new field added to the planner but not the schema stops the run; the fix is to update the schema and the card together.

## 6. Diagram

```mermaid
flowchart TD
    A[result dict] --> B{schema check}
    B -->|types and ranges ok| C[write JSON]
    B -->|mismatch| D[stop, no file]
    E[output.schema.json] --> B
```
