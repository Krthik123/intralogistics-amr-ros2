# Algorithm card: tools/factory_quote.py

## 1. Purpose

Answer the buyer's three questions for the POC2 factory (ship-plan step 7): how many robots, how many chargers, and what it costs in rupees. It writes no new simulator and almost no new maths: it feeds the factory's inputs to two earlier projects and joins their answers on one page.

- **p10 AMR quote** (`projects/p10-amr-quote`): a fleet simulator that tries 1, 2, 3 ... robots, and a cost model (capex, labour saving, running cost, payback).
- **p06x charger planner** (`projects/p06x-charger-planner`): a battery simulator that tries 1, 2, 3 ... chargers under three charging rules.

Words: **capex** = one-time spend on equipment. **Payback** = months until the yearly saving has repaid the capex. **Utilisation** = share of time a robot is busy. **State of charge (SoC)** = how full the battery is, 0 to 1.

## 2. Inputs and outputs

- Input: `quote/factory_inputs.yaml`, 39 entries, each with value, unit and source (a POC2 file line, or "assumed").
- Input (code): the p10 and p06x packages, imported from their own folders.
- Output: `quote/factory-quote.md`, the quote page. With `--check`, no file is written; exit 1 if the saved page is stale.
- Exit status: 0 ok; 1 bad input, stale page, or no fleet meets the target.
- Units: metres, seconds, watts, watt-hours, rupees (INR).

## 3. Algorithm

1. Read the inputs file. Every entry must have value, unit and source, or the run stops naming the key. `tools/factory_quote.py:load_inputs`
2. Check each source. "assumed ..." passes, and the page will list it as assumed. Otherwise the source must cite `file:line`; the file and line must exist, and for a number, that line must contain it. So `robot.speed_m_per_s: 0.5` is refused if `nav2_params.yaml:178` stops saying 0.5. `tools/factory_quote.py:check_source`
3. Check every number against its allowed range (`INPUT_RANGES`: finite, whole where a count, between a lowest and highest value, shifts not longer than a day) before any simulator runs. `tools/factory_quote.py:check_input_ranges`
   Then build p10's decisions (speed, stop time, prices, simulator settings) and the floor graph (aisles, machine A, line B, charger) from the entries. `tools/factory_quote.py:p10_decisions`, `tools/factory_quote.py:p10_floor`
4. Robots: run p10's search. It plays one seeded day of part orders with 1 robot, then 2, and stops at the first fleet that serves every order with mean utilisation at or under 80 %. `tools/factory_quote.py:build_quote`
5. Rupees: p10's cost model for that fleet: capex = robots x price; labour saving = moves per year x 90 s x wage x 1.3 overhead; running cost = 8 % of capex a year; net = saving - running. `tools/factory_quote.py:build_quote`
6. Work out what the charger planner needs: busy seconds per move = utilisation x robots x 3600 / moves per hour (from step 4's result), and the one-way drive to the charger = shortest aisle route from machine A and line B to the charger, averaged, divided by speed. `tools/factory_quote.py:mean_trip_to_charger_s`
7. Chargers: build p06x's flat settings (battery, charging rules, robots from step 4, and a run as long as all shifts back to back, shift length x shifts per day, with the break windows repeated each shift, so the later shifts drain the batteries too) and run its planner. It compares a run with endless batteries against runs with real batteries and 1 to 4 chargers, and picks the fewest chargers whose lost moves stay under 2 %. `tools/factory_quote.py:p06x_config`
8. Add the chargers to the money: charger capex = chargers x price; total capex = robots + chargers; payback = total capex / (net saving / 12), or "never" if net saving is not positive. `tools/factory_quote.py:build_quote`
9. Write the page: an "ASSUMED PRICES" warning with the count of assumed inputs, the answer table, the business case section when one is given, the fleet sizes tried, the worked-out values, every input with its source, and "Not real yet". No date or timing is printed, so the same inputs give the same page. `tools/factory_quote.py:render_page`
10. Build the full page: the quote, plus the business case section from `tools/business_case.py` when `quote/scenarios.yaml` exists (`--scenarios` picks another file; a missing file leaves the section out). `tools/factory_quote.py:build_page`
11. Write the file, or in `--check` mode compare it with the saved page. `tools/factory_quote.py:main`

## 4. Parameters and decisions

- All numbers live in `quote/factory_inputs.yaml` (see its card). This file holds none.
- Result on 2026-11-29: **2 robots, 1 charger, total capex Rs 51,50,000, payback 53.3 months** with the old assumed wage (Rs 250/hour). Round 3 (same day): with the cited legal minimum wage (Rs 105/hour, overhead 1.29) the labour saving falls to Rs 6,50,160 a year and **payback becomes 247.0 months**: at minimum wage two Rs 25 lakh robots do not pay back. Still an example, not a price: 33 of 39 inputs are assumed.
- Coder choice: reuse p10 and p06x unchanged (their 73 and 21 tests still pass) instead of rewriting them.
- Round 4 (same day): the charger moved to the real dock pose (rupees unchanged), and the page gained "When an AMR pays off in an Indian factory" (54 scenarios; see the `business_case.py` card). The base answer is still 247.0 months.
- Coder choice: charger service and electricity are not counted (p10's running cost covers robots only); the page says so.

## 5. What breaks

- p10 or p06x moved or renamed: the imports at the top fail at once. `_Distances` is a private p10 helper; if p10 renames it, `mean_trip_to_charger_s` fails loudly, not silently.
- A cited line changes (for example Nav2 top speed raised to 0.8): the run stops with "does not contain the value". Update the inputs file to match.
- A number outside its range, NaN or infinite (for example `fleet_search.sim_hours: 1e6`, or a zero speed): refused by name before any simulator runs. Before Q28 the first made p10 grow memory past 8 GB, and a zero speed crashed with a division by zero. The upper caps are assumed; widen them in `INPUT_RANGES` if a real site needs it.
- Orders per hour raised past what 10 robots can serve: "no fleet ... meets the target". Raise `fleet_search.max_robots`.
- No charger count up to `dock.max_chargers` keeps losses under 2 %: the page says "tolerance NOT met" next to the charger count.
- Someone edits `quote/factory-quote.md` by hand: `make quote` overwrites it and the test `test_saved_page_is_up_to_date` fails until it is rebuilt.

## 6. Diagram

```mermaid
flowchart LR
    I["factory_inputs.yaml"] -->|check sources| L["load_inputs"]
    L --> F["p10 floor + decisions"]
    F -->|try 1, 2, ... robots| S["p10 search"]
    S -->|robots| C["p10 cost: rupees"]
    S -->|busy s per move| P["p06x charger planner"]
    F -->|drive to charger| P
    P -->|chargers| M["add charger capex, payback"]
    C --> M
    M --> Q["factory-quote.md"]
```
