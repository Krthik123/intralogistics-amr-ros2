# Algorithm card: contracts/p10_types.py

## 1. Purpose

The one set of data shapes every part of P10 uses to talk to the others: the floor graph, the simulator result, the decisions and the report. It also reads and checks the decisions file, so a bad value stops the run before any number is produced.

## 2. Inputs and outputs

- Input: a path to `decisions.yaml` (text, YAML mapping).
- Output: a `Decisions` object with typed fields, each rupee value either a number in INR or `None`.
- Output: plain dataclasses (`Node`, `Edge`, `Box`, `FloorGraph`, `SiteProfile`, `Task`, `SimResult`, `CostResult`, `SearchRow`, `Report`) with units in the field names: `_m` metres, `_s` seconds, `_inr` rupees, `_per_hour` per hour.

## 3. Algorithm

1. Read the YAML file and check it is a mapping whose currency is `INR`; any other currency stops the run. `contracts/p10_types.py:load_decisions`
2. Copy each section into its typed dataclass, turning every fraction-type value into a checked float between 0 and 1, and every rupee value into a number or `None`. `contracts/p10_types.py:_fraction`
3. Refuse a missing key by name, so the error says which line of the file to fix. `contracts/p10_types.py:load_decisions`
4. List the rupee values still `None` that a quote needs. The quote refuses to run while this list is not empty. `contracts/p10_types.py:Decisions.missing_for_quote`
5. Convert a finished report to a plain dictionary with the same field names as the JSON schema, so the report writer can dump it without a second mapping. `contracts/p10_types.py:Report.to_dict`

## 4. Parameters and decisions

- `_fraction` range 0 to 1: a share of time or a share of capex. Set by the lead; a value outside the range is a typing error, not a choice.
- `overhead_factor` must be 1.0 or more: a multiplier below 1 would mean the labour costs less than the wage. Coder default, lead's rule.
- `warmup_hours` 0 or more and less than `sim_hours`: otherwise the counted time is zero or longer than the run. Coder default.
- `peak_factor` 1 or more, as `decisions.yaml` says: below 1 the busiest hour would be quieter than the rest.
- A rupee value must be a finite number, 0 or more, or null: NaN and infinity are refused (YAML reads `.nan` and `.inf` as numbers, and NaN would pass a plain `< 0` check).
- `max_robots` at least 1. Coder default.
- Every rupee key in `decisions.yaml`: set by the founder or the buyer, never the coder.

## 5. What breaks

- A fraction typed as a percentage (92 instead of 0.92): caught by step 2; without it the robots would look 92 times more available.
- A rupee value guessed into the file: the tool would print a confident payback from a number nobody gave. The null rule is the guard.
- An empty warmup or a warmup longer than the run: the statistics come from zero time, so utilisation shows as zero or infinity.

## 6. Diagram

```mermaid
flowchart LR
    Y[decisions.yaml] --> L[load_decisions] --> C{checks pass?}
    C -->|no| E[DecisionsError names the key]
    C -->|yes| D[Decisions object] --> M{rupee nulls?}
    M -->|yes| R[quote refused]
    M -->|no| Q[quote runs]
```
