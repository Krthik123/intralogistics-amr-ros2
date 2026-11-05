# Algorithm card: tests/test_contracts.py

## 1. Purpose

Prove that the shared contracts load and mean what the plan says, and that the coverage checker catches a file with no card and accepts one with a card.

## 2. Inputs and outputs

- Inputs: the contract files in contracts/ (poc1_types.py, mqtt_topics.json, decisions.yaml), the checker script in tools/, and temporary folders that the tests build.
- Output: pytest pass or fail. The tests print nothing else.
- Units: none; the checks compare names, counts and rates (0 to 1).

## 3. Algorithm

1. At module load, put the contracts folder on the import path and import poc1_types, so every test uses the real file; this check is then run by the first test. `tests/test_contracts.py:test_contracts_import_and_names`
2. Check the names and sizes: six joints in order, 240 x 320 x 3 images, two cameras, three destinations, and the part-name rules. `tests/test_contracts.py:test_contracts_import_and_names`
3. Check the SubTask and EvalMetrics rules: a valid task round-trips to JSON, and bad places, bad parts and rates above 1 are refused. `tests/test_contracts.py:test_subtask_and_eval_metrics`
4. Load decisions.yaml and check the eleven keys and two of Karthik's values. `tests/test_contracts.py:test_decisions_load`
5. Load mqtt_topics.json and check the POC1, dashboard and VDA 5050 topics, and the version on each VDA payload. `tests/test_contracts.py:test_mqtt_topics`
6. Write a small POC folder with one file that has no card in a temporary folder, and run the checker on it; expect exit status 1 and the file name in the output. `tests/test_contracts.py:test_coverage_fails_without_card`
7. Add a complete card with a real pointer to that folder and run again; expect exit status 0. `tests/test_contracts.py:test_coverage_passes_with_card`
8. Use a card whose pointer names a missing function; expect failure. `tests/test_contracts.py:test_coverage_fails_on_bad_pointer`
9. Remove the What breaks section; expect failure that names the section. `tests/test_contracts.py:test_coverage_fails_on_missing_section`
10. Run the checker on the real repository; expect exit status 0. `tests/test_contracts.py:test_coverage_passes_on_repo`
11. Build the temporary POC folder with its one dummy file. `tests/test_contracts.py:_make_poc`
12. Run the checker script as a separate Python process, so the test sees its real exit status and output. `tests/test_contracts.py:_run_checker`

## 4. Parameters and decisions

- The dummy file name omnisort/dummy.py and the fixture card text: fixed by the coder to exercise each failure.
- The expected decision key set and the two checked values: copied from the plan's decisions list (P1-3 threshold 0.6, P2-3 distances 1.5 m and 0.5 m).
- Test needs pytest and PyYAML installed; the install line is in the module docstring.

## 5. What breaks

- A renamed decision key in decisions.yaml: test_decisions_load fails and names the difference.
- A changed function name in a file with a card: the card's pointer test fails at test_coverage_passes_on_repo, which names the card and the step.
- PyYAML missing: the module fails at import, before any test runs; the fix is pip install pyyaml.
- The temporary folder helper writing to the real repo by mistake: the root is always tmp_path, so the real repo is never changed.

## 6. Diagram

```mermaid
flowchart LR
    T[pytest] --> C[contract checks]
    T --> D[decisions check]
    T --> M[topics check]
    T --> X[temp POC folder]
    X --> R[run checker]
    R --> E[exit status]
```
