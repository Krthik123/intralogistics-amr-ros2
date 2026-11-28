# Algorithm card: tools/business_case.py

## 1. Purpose

Answer "is the factory AMR worth it in India?" honestly. It reruns the same quote tool under what-if changes (shifts, working days, wage, robot price), finds the break-even points, and writes the section "When an AMR pays off in an Indian factory" on the quote page. It changes no input silently: every scenario value has a source or says "assumed".

Words: **break-even** = the point where a change stops losing money. **Employer cost per worked hour** = wage x overhead, what one hour of a person's work really costs the factory. **Scenario** = one set of changed inputs.

## 2. Inputs and outputs

- Inputs: `quote/factory_inputs.yaml` (the base quote, unchanged) and `quote/scenarios.yaml` (the changes and the 36-month target).
- Output: a Markdown section (four tables, a "What this says" list, the scenario inputs) that `factory_quote.py` puts after the answer table. Run alone, it prints the section.
- Units: rupees, months, hours a year, rupees per worked hour.

## 3. Algorithm

1. Read `scenarios.yaml`. Each value must have a unit and a source, checked the same way as the quote inputs: a cited line must hold the number. `tools/business_case.py:load_scenarios`
2. For one scenario, list the five inputs it changes: shifts per day, working days, wage, overhead, and robot price (list price x factor). `tools/business_case.py:overrides`
3. Copy the quote inputs with only those values changed; each changed source is marked "scenario override of: ...", and an unknown key is refused. `tools/business_case.py:apply`
4. Run the quote tool on the copy, so p10 recounts the robots, p06x recounts the chargers and p10's cost model gives the rupees. Hours saved = moves per year x 90 s / 3600. `tools/business_case.py:run`
5. Do this for every combination: 3 shift counts x 2 day counts x 3 wages x 3 prices = 54 runs (about 3 s). `tools/business_case.py:build`
6. Break-even cost per hour: net saving = 0 needs service cost / hours saved; payback in the target months needs (service cost + 12 x capex / target) / hours saved. `tools/business_case.py:Result.break_even_cost_per_hour`
7. Break-even shift count: the fewest shifts per day whose payback is within the target, or none. `tools/business_case.py:BusinessCase.fewest_shifts`
8. Write the tables: one change at a time from the base (the 7-day row only when that option exists), the full payback grid (bold = within target), break-even cost per hour per shift pattern and price, fewest shifts per wage, days and price. `tools/business_case.py:render_section`
9. Write the verdict lines, taking every number from the runs and the inputs, none typed in; the first line says whether the base meets the target. `tools/business_case.py:verdict`
10. Return an empty section when there is no scenarios file, so the quote still builds; refuse when the base scenario's payback differs from the quote's (edited quote inputs would make every "one change" row compare against the wrong base). `tools/business_case.py:section`

## 4. Parameters and decisions

- Results on 2026-11-29: base 247 months; 1 shift never pays back (net -Rs 74,920 a year); 3 shifts 107; 7 days 172; robot -20 % 151, -40 % 92. Only two of 54 cells are within 36 months: ASI upper-bound pay, 3 shifts, robot -40 %: 35 months (6 days) and 29 (7 days).
- Robots (2) and chargers (1) never change across the 54 runs, because none of the changes alters the load per hour.
- Wages: the legal minimum (Rs 135 per worked hour with overhead 1.29), the official average factory worker from ASI 2024-25 (Rs 110, overhead 1.16 because ASI wages already include leave and bonus), and the ASI pay per person engaged (Rs 185, an upper bound because it includes supervisors). The average worker costs less than the Area A minimum, so the minimum is not a low guess.
- Coder choice: the 36-month target, 350 days for a 7-day week (300 x 7/6) and the price cuts are assumed and say so.
- Coder choice: robot service stays 8 % of the robot price, so a cheaper robot also costs less to service.

## 5. What breaks

- `scenarios.yaml` drops `six_day` or `legal_minimum`: refused, because the base scenario must match the quote.
- A scenario value changed without its cited line: refused ("does not contain the value").
- A scenario key that is not a quote input: refused by `apply`, never silently ignored.
- A change that does alter the load (for example more orders per hour) would recount robots, which is right; then the "counts never change" test fails and must be rethought, not loosened.
- p10's cost formula changes: the break-even formulas here would no longer match; the test that runs the tool at the break-even wage catches it.

## 6. Diagram

```mermaid
flowchart LR
    S[scenarios.yaml] -->|check sources| L[load_scenarios]
    I[factory_inputs.yaml] --> A[apply overrides]
    L --> A
    A -->|54 copies| Q[factory_quote build_quote]
    Q --> R[results grid]
    R --> B[break-even cost per hour]
    R --> F[fewest shifts]
    R --> V[verdict lines]
    B --> P[quote page section]
    F --> P
    V --> P
```
