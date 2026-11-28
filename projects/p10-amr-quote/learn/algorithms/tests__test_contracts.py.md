# Algorithm card: tests/test_contracts.py

## 1. Purpose

Proves that the shared contracts keep their promises: the decisions file loads and refuses bad values, every value has a unit comment, the demo fills every rupee value, the report schema accepts a good report and refuses an invented field, and the floor graph lookup works.

## 2. Inputs and outputs

- Input: `contracts/decisions.yaml`, `contracts/report.schema.json`, `examples/decisions.demo.yaml`, and small in-memory examples.
- Output: pass or fail per test. Run with `python3 -m pytest projects/p10-amr-quote/tests/test_contracts.py -q`.

## 3. Algorithm

1. Build an example report from the dataclasses, the same way C3 will. `tests/test_contracts.py:_example_report`
2. Load the real decisions file and check the nulls are exactly the two rupee values a quote needs. `tests/test_contracts.py:test_decisions_file_loads_with_nulls_allowed`
3. Scan each value line in the decisions file for a `#` comment, so no number lacks its unit. `tests/test_contracts.py:test_every_decision_line_has_a_unit_comment`
4. Write a broken copy of the decisions file (an availability of 1.5, a missing key) and check the loader names the bad key. `tests/test_contracts.py:test_decisions_rejects_bad_fraction`
4a. Write copies of the demo decisions with NaN or infinite rupees, a peak factor of 0.5 and a warm-up of -1, check each is refused by name, and check the boundaries (peak 1, warm-up 0, capex 0) still load. `tests/test_contracts.py:test_decisions_rejects_values_outside_their_range`, `tests/test_contracts.py:test_decisions_keep_the_boundary_values`
4b. Import `p10.cost` and `p10.fleet_sim` in a fresh Python with only `src` on the path. `tests/test_contracts.py:test_cost_and_fleet_sim_import_on_their_own`
5. Check the schema accepts the example report and refuses an extra field. `tests/test_contracts.py:test_report_schema_accepts_example_report`

## 4. Parameters and decisions

- The example values in the tests (120 orders an hour, 3 robots) are test data, not a quote. Coder choice.
- The regex for a value line (`[a-z_]+: .+`) is a coder choice: it catches indented keys with values only.

## 5. What breaks

- A test that passes with the schema loose: the schema test would still pass with a bad report. The extra-field test guards against this.
- A test that uses real rupee numbers: it would pin a figure nobody sourced. The tests use only example values, labelled as such.

## 6. Diagram

```mermaid
flowchart LR
    E[example report] --> V[schema check]
    Y[decisions.yaml] --> L[loader check]
    V --> P{all pass?}
    L --> P
    P -->|yes| G[contracts green]
    P -->|no| F[names the test and key]
```
