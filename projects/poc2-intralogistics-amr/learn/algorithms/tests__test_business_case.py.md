# Algorithm card: tests/test_business_case.py

## 1. Purpose

Pin every business case number by working it out by hand from the quote's own formulas and checking the tool gets the same, so a silent change in an input, a formula or a source shows up as a failing test.

## 2. Inputs and outputs

- Inputs: `quote/factory_inputs.yaml`, `quote/scenarios.yaml`, `quote/sources.md`, the saved quote page.
- Output: 25 pass or fail results, plain Python, about 10 s.

## 3. Algorithm

1. Hand formulas: hours saved = 40 x 8 x shifts x days x 90 / 3600; payback = capex / ((hours x cost per hour - service) / 12), with capex and service scaled by the price factor. `tests/test_business_case.py:payback`
2. Inputs: every scenario value is sourced or assumed; the ASI wages cite OFFICIAL lines and the divisions 228037 / 2400 and 382451 / 2400 give 95.0 and 159.4; a wrong value on a cited line is refused. `tests/test_business_case.py:test_asi_wages_cite_official_lines`
3. Overrides change exactly the named inputs and leave the base inputs untouched; an unknown key is refused. `tests/test_business_case.py:test_a_scenario_changes_only_its_named_inputs`
4. Eight scenarios match the hand formula and a pinned value (244.6, 579.1, 474.6, 319.3, 433.7, 192.3, 46.8, 57.4 months); the base equals the plain quote (1830.1); one shift never pays back; 3 robots in all 54 runs, 1 charger except the 18 one-shift runs, which need 2. `tests/test_business_case.py:test_scenario_payback_matches_the_hand_formula`
5. Break-even: the formulas give Rs 125 and Rs 656.25 per worked hour at the base pattern, and running the quote tool at those wages gives net saving 0 and a 36-month payback. `tests/test_business_case.py:test_tool_agrees_at_the_break_even_wage`
6. Fewest shifts: none for every wage and price in the grid (since the 3-robot quote of 2026-12-03; the best cell, 3 shifts, 7 days, ASI upper bound at -40 %, is 46.8 months). `tests/test_business_case.py:test_fewest_shifts_to_reach_the_target`
7. The page carries the section before the fleet table and is up to date; with no scenarios file the page is exactly the old quote page; edited quote inputs are refused; the verdict follows the target and a file without the 7-day option still builds. `tests/test_business_case.py:test_verdict_follows_the_target`

## 4. Parameters and decisions

- Expected numbers come from the hand formula first; the rounded pins (to 0.05 month) make a reader see the value without running anything.
- The break-even check runs the real tool rather than trusting the closed formula, so a change in p10's cost model is caught.

## 5. What breaks

- `scenarios.yaml` or a base input changed: the hand formulas and pins fail, by design; update both through the tool, never loosen a pin.
- `quote/sources.md` lines move: the line-number checks (30, 31, 33-35) fail.
- The saved page edited by hand or stale: the page test fails until `make quote` rebuilds it.

## 6. Diagram

```mermaid
flowchart LR
    H[hand formulas] --> C{same as tool?}
    T[business_case runs] --> C
    C --> P[pinned paybacks]
    T --> BE[break-even wages]
    BE -->|rerun quote| Z[net 0, payback 36]
    T --> PG[page up to date]
```
