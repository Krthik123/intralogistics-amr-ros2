# Algorithm card: quote/scenarios.yaml

## 1. Purpose

Hold the what-if changes for the business case, each with its unit and source, apart from the base quote inputs so the base quote never changes by accident.

## 2. Inputs and outputs

- Read by: `tools/business_case.py` (and so by `make quote`).
- Shape: `target_payback_months`; `shifts_per_day` (a list); `working_days` (`six_day`, `seven_day`); `wages` (three options, each a wage and an overhead, plus a long and a short label); `robot_price_factors` (a list).
- Source forms: `<POC2 file>:<line> ...` (checked) or `assumed: ...`.

## 3. Algorithm

This file has no code; the steps are how the tool uses it.

1. Every value is read with its unit and source and checked; a cited line must hold the number. `tools/business_case.py:load_scenarios`
2. Each scenario takes one shift count, one day count, one wage option and one price factor, and changes only the matching quote inputs. `tools/business_case.py:overrides`
3. The target decides which cells are bold and the break-even shift count. `tools/business_case.py:BusinessCase.fewest_shifts`

## 4. Parameters and decisions

- Sourced: legal minimum Rs 105 an hour and overhead 1.29 (the base quote's own lines); ASI 2024-25 average worker Rs 95.0 and pay per person engaged Rs 159.4 per worked hour, each with overhead 1.16 (`quote/sources.md` lines 33-35, worked from the official MoSPI factsheet figures on lines 30-31).
- Assumed: target 36 months; shifts 1, 2, 3; 300 days (the base) and 350 days (300 x 7/6); robot price 1.0, 0.8, 0.6.
- Why overhead 1.16 for ASI pay: ASI's own definition puts leave pay and bonus inside wages and leaves employer PF and ESI out (`sources.md` line 32), so only PF, EDLI and ESI are added.

## 5. What breaks

- An ASI figure changed without updating its `sources.md` line: refused.
- The 1.16 overhead used with the legal minimum wage: leave and bonus would be missed, and the minimum would look cheaper than it is.
- A wage option without `short`: the tool stops with a missing-key error.

## 6. Diagram

```mermaid
flowchart LR
    T[target 36 months] --> B[business_case]
    SH[shifts 1-3] --> B
    D[300 or 350 days] --> B
    W[3 wage options] --> B
    P[price list, -20, -40 %] --> B
    SRC[sources.md lines] -->|checked| W
```
