# Algorithm card: charger_planner/cli.py

## 1. Purpose

The command the demo runs: read the decisions file, run the planner, check the result against the output schema, and write the JSON and HTML files.

## 2. Inputs and outputs

- load_decisions: path to contracts/decisions.yaml; returns a dictionary keyed "section.key" with plain values (numbers, or a list for window start times).
- main: command-line arguments --decisions, --schema, --json, --html; writes two files and prints a summary; returns 0 on success.

## 3. Algorithm

1. Read the YAML file with safe loading, so the file cannot run code. `charger_planner/cli.py:load_decisions`
2. Flatten each section into "section.key" and keep the value of each entry. An entry with no value is an error. `charger_planner/cli.py:load_decisions`
3. Run the planner on the flattened values. `charger_planner/cli.py:main`
4. Validate the result against contracts/output.schema.json; a mismatch stops the run before any file is written. `charger_planner/cli.py:main`
5. Write the JSON with indentation and the HTML report. `charger_planner/cli.py:main`
6. Print the per-policy minimum chargers and the recommendation for the terminal. `charger_planner/cli.py:main`

## 4. Parameters and decisions

- The default paths are relative to the project folder, so the command works from any directory.
- Output paths are given by the demo script; nothing is hard-coded to a warehouse.

## 5. What breaks

- A decisions entry missing its value: the run stops with a message naming the key.
- The schema check fails: the planner has produced a field the contract does not allow; no file is written, which is the point.
- Writing to a read-only folder: the operating system raises an error; no partial result is claimed.

## 6. Diagram

```mermaid
flowchart LR
    A[decisions.yaml] --> B[load_decisions]
    B --> C[plan]
    C --> D[schema check]
    D -->|pass| E[write JSON]
    D -->|pass| F[write HTML]
    E --> G[print summary]
    F --> G
```
