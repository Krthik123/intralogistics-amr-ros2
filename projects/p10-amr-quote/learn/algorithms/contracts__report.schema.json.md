# Algorithm card: contracts/report.schema.json

## 1. Purpose

The contract for the quote file the buyer and the tests read. It lists every field the report must have, its type and its range, and it refuses any field that is not listed, so a made-up price cannot slip into a quote.

## 2. Inputs and outputs

- Input: a `report.json` written by C3 (a JSON object).
- Output: pass or fail, with the first field that breaks the schema. Units are in the field names: `_inr` rupees, `_months` months, `utilisation_mean` a fraction from 0 to 1.

## 3. Algorithm

1. Build the report as a dictionary from the `Report` dataclass, so the field names match the schema exactly. `contracts/p10_types.py:Report.to_dict`
2. Check the dictionary against this schema: required keys present, types right, numbers in range, no extra keys (`additionalProperties: false`). The check runs in the test suite. `tests/test_contracts.py:test_report_schema_accepts_example_report`
3. A report with an extra field (for example an invented price) must fail the check. `tests/test_contracts.py:test_report_schema_refuses_extra_field`
4. When no fleet size meets the target, `recommended_robots` and `cost` are `null`: the report then shows no rupee figure at all. `tests/test_contracts.py:test_report_with_no_fleet_meeting_target_has_null_cost`

## 4. Parameters and decisions

- `search` lists one row per fleet size, smallest first: lets the buyer see why the recommended number is the recommended number.
- `payback_months` may be `null`: a zero or negative net saving has no payback. Coder choice, lead's rule.
- `not_real` must have at least one item: every report says what it does not model. Lead's rule.
- `schema_version` is the constant `"1"`: a change to the shape bumps it.

## 5. What breaks

- A missing `not_real` list: the buyer reads a payback as a promise. The schema refuses it.
- A `payback_months` with no cost: the number would be shown without its basis. The null rule keeps them together.
- A changed field name in the Python code without the schema: the check fails loudly, which is the point.

## 6. Diagram

```mermaid
flowchart LR
    R[Report.to_dict] --> S{matches schema?}
    S -->|no| F[fail: names the field]
    S -->|yes| W[report.json for the buyer]
```
