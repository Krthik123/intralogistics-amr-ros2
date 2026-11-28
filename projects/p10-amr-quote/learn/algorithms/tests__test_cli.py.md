# Algorithm card: tests/test_cli.py

## 1. Purpose

Proves the command line runs the way the demo says: the empty rupee values refuse with status 2 and the `refused:` line, bad input gives status 1, and (once C1 and C2 are on the branch) a full run writes both files, the report validates, the same seed gives the same bytes, and `world` writes an SDF 1.9 file.

## 2. Inputs and outputs

- Inputs: the real `contracts/decisions.yaml` (rupees empty), `examples/decisions.demo.yaml`, a missing path, a copy of the demo with a bad availability, and `examples/floor_small.json` when it exists.
- Outputs: pass, fail or skip per test, with the skip reason printed. Run with `python3 -m pytest projects/p10-amr-quote/tests/test_cli.py -q`.

## 3. Algorithm

1. Start the command in a new Python process with `PYTHONPATH=src`, as the demo does. `tests/test_cli.py:_run`
2. Check the refusal: status 2, the `refused:` line for the capex key and the wage key, and no report file. `tests/test_cli.py:test_refuses_with_status_2_when_rupee_values_are_empty`
3. Check the refusal happens before the floor is read, by giving a floor path that does not exist. `tests/test_cli.py:test_refusal_happens_before_the_floor_is_read`
4. Check a bad availability gives status 1 and names the key on stderr. `tests/test_cli.py:test_bad_decisions_file_exits_1_with_the_key_named`
5. Check the skip rule: the full-run tests are skipped with the missing modules listed until C1 and C2 are present. `tests/test_cli.py:_c1_c2_missing`
6. Check a full run writes both files and the schema accepts the report. `tests/test_cli.py:test_full_run_report_validates_against_the_schema`
7. Check two runs with `--seed 1` give the same bytes. `tests/test_cli.py:test_same_seed_gives_byte_identical_report`

## 4. Parameters and decisions

- The skip rule is a coder choice: the tests stay visible as skips, and never count as passes, until the modules exist.
- Timeout of 300 seconds per run: coder default, generous for a one-floor run.

## 5. What breaks

- A skip that hides a real failure: once C1 and C2 land, the skipped tests must run. The report lists them as skipped until then.
- A refusal test that passes because the floor path is wrong: the refusal test uses a path that does not exist, so it proves the order of checks, not the floor.

## 6. Diagram

```mermaid
flowchart LR
    A[test] --> B[subprocess python3 -m p10]
    B --> C{exit status}
    C -->|2| D[refusal checks]
    C -->|1| E[error checks]
    C -->|0| F[file and seed checks]
```
