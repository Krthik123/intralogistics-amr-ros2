# Algorithm card: contracts/decisions.yaml

## 1. Purpose

The single file where every number a person can change lives: robot speed, wait times, the labour and running rules, the simulation settings and the rupee values. Changing a number here changes the quote and nothing else.

## 2. Inputs and outputs

- Input: this file, read by `load_decisions` in `contracts/p10_types.py`.
- Output: the values the simulator (C2) and the cost model (C2) use. Times in seconds or hours (named in the key), fractions from 0 to 1, rupees in INR or `null`.

## 3. Algorithm

1. Each key is one tunable value; its comment gives the unit, what it controls and whether the default is a coder choice or a sourced figure. `contracts/p10_types.py:load_decisions`
2. Rupee values are `null` until a vendor or buyer gives them; the quote then refuses and names the key. `contracts/p10_types.py:Decisions.missing_for_quote`
3. The file is checked at each run (ranges, required keys, currency) before any number is produced. `contracts/p10_types.py:load_decisions`
4. A test checks that every value line has a comment, so no number arrives without its unit. `tests/test_contracts.py:test_every_decision_line_has_a_unit_comment`

## 4. Parameters and decisions

- `capex_per_amr_inr`, `operator_wage_inr_per_hour`: rupees, given by a vendor quote and the buyer. Null now.
- `speed_m_per_s`, `load_unload_s`, `availability`, `human_seconds_per_task`, `overhead_factor`, `service_pct_of_capex_per_year`, `peak_factor`, `utilisation_target`: coder defaults, untested. Each comment says so.
- `sim_hours`, `warmup_hours`, `random_seed`, `max_robots`: simulation settings. Coder defaults.

## 5. What breaks

- Speed too high for the real AMR: fewer robots are predicted than the site needs. Check against the POC2 limits before quoting.
- `human_seconds_per_task` too low: labour saving looks small and payback looks long. Time it on the buyer's floor.
- `availability` too high: the fleet looks more productive than a real charging schedule allows.
- A rupee value typed from a guess: the payback is a made-up number in a document the buyer reads. The null rule exists to stop this.

## 6. Diagram

```mermaid
flowchart LR
    K[one key: value # unit] --> P[load_decisions] --> R{null rupee?}
    R -->|yes| X[quote refused, key named]
    R -->|no| U[simulator and cost model use it]
```
