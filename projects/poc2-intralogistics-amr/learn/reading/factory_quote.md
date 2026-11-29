# Reading guide: `factory_quote.py` (robots, chargers and rupees)

File: `tools/factory_quote.py`, 473 lines. Written 2026-11-29 for a reading session with Claude.
Card: `learn/algorithms/tools__factory_quote.py.md`. Output it writes: `quote/factory-quote.md`.

**Big picture first**: the buyer's question is "how many robots, how many chargers, what does it cost, when does
it pay back?" This file answers it by reusing two earlier projects and adding only the glue (4-9).

```
 factory_inputs.yaml ─► load_inputs (every value has unit + source) ─► p10 fleet search ─► fewest robots + cost
                                                                       └► p06x battery sim ─► fewest chargers
                                                            add charger capex ─► payback ─► factory-quote.md
```

## Lines 1-19: the promise
Reuses p10 (fleet simulator and cost model, 5-6) and p06x (charger planner, 7-8); "The only new arithmetic is
charger capex and the payback once the chargers are added" (9). Every input has a unit and a source (11). Same
inputs give the same page (12). `--check` exits 1 if the saved page is stale (16), which is how CI catches a
quote nobody regenerated.

## Lines 33-49: finding and importing the two old projects
Paths are worked out from this file's own place (33-38), the two projects are put on Python's search path
(40-42), then their functions are imported (44-49).

## Lines 51-72: the honesty rule
- 51 `ASSUMED = "assumed"`; 53 a pattern that finds `file:line` in a source.
- `Entry` (61-72): value, unit, source; `assumed` is true when the source starts with "assumed".

## Lines 93-125: `check_source` (read slowly; this is what makes the quote defensible)
A source must be either "assumed" or a real POC2 file line (104). It refuses a missing file (112-113) or a line
that does not exist (116-117), and for a number, the cited line must actually contain that number as a whole token (118-125: 2 is not read out of "P2-3").
`_number_forms` (93-100) lets 2, 2.0 and 2 all match. So a quoted price cannot silently drift from its source.

## Lines 128-153: `load_inputs`
Reads `factory_inputs.yaml` section by section into `{"section.key": Entry}`, refusing an empty value, unit or
source (138-140) and checking each source (142).

## Lines 162-226: the range check (Q28)
`INPUT_RANGES` (167-205) gives every number the quote reads a lowest and highest value, and says if it must be
whole. `check_input_ranges` (208-226) refuses a missing, NaN, infinite, non-whole or out-of-range value by name, and
shifts longer than a day, before any simulator runs (`build_quote` calls it first, 307). Why: p10's own checks sit
in its file loader, which this tool skips, and the seeded probe found `sim_hours` 1e6 or NaN made the simulators
grow memory past 8 GB. NaN is the trap: `nan < 0` and `nan > 24` are both false, so it slips past plain limits.

## Lines 229-263: turning inputs into p10's settings
`p10_decisions` (229-255): robot speed, load/unload time, availability, price; wage and overhead; service cost;
simulator settings. `p10_floor` (258-263): the floor graph plus orders per hour, shift hours, shifts, working days.

## Lines 266-302: glue for the charger planner
`mean_trip_to_charger_s` (266-276): average one-way drive time from the work stations to the nearest charger.
`p06x_config` (279-302): the battery and policy inputs plus p10's result (robots, busy seconds per move, trip time).

## Lines 305-348: `build_quote`, the heart
1. 311-315: try fleet sizes, keep those that meet the target, pick the smallest (315). None -> clear error (313-314).
2. 316: cost for that fleet.
3. 319: busy seconds per move = utilisation x robots x 3600 / moves per hour.
4. 321-323: charger planner -> number of chargers.
5. 325-328: add charger capex; payback months = total capex / (net saving per year / 12); never if saving <= 0.

Today's page (`quote/factory-quote.md` 11-19): 2 robots, 1 charger, total capex ₹51,50,000, net saving
₹2,50,160 a year, payback 247.0 months. Check: 51,50,000 / (2,50,160 / 12) = 247.0. Ask: what drives that
number? (Labour saving ₹6,50,160 is eaten by ₹4,00,000 robot service a year; the business case in
`tools/business_case.py` tests 3 shifts and higher wages.)

## Lines 363-429: `render_page`
Deterministic Markdown, "no dates, no timings" (364). The red banner first (374-376: assumed prices, not a real
quote), then the answer table, fleet sizes tried, derived values, every input with its source (assumed ones in
bold, 417), and the "Not real yet" list (421-428).

## Lines 432-473: `build_page` and `main`
`build_page` adds the business-case section (432-437). `main` writes the page, or with `--check` compares it to
the saved one (459-465); any bad input prints one error line and exits 1 (453-458), and a `--scenarios` file
named but missing is an error too (448-452), so a typo cannot silently drop the business case.

## Explain it back in one breath
Every input carries a unit and a checked source; the old fleet simulator picks the fewest robots that meet the
target and prices them, the old battery simulator picks the fewest chargers, this file adds charger cost and
payback, and writes one page that CI keeps up to date.
