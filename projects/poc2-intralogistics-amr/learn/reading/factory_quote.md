# Reading guide: `factory_quote.py` (robots, chargers and rupees)

File: `tools/factory_quote.py`, 389 lines. Written 2026-11-29 for a reading session with Claude.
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

## Lines 32-48: finding and importing the two old projects
Paths are worked out from this file's own place (32-37), the two projects are put on Python's search path
(39-41), then their functions are imported (43-48).

## Lines 50-71: the honesty rule
- 50 `ASSUMED = "assumed"`; 52 a pattern that finds `file:line` in a source.
- `Entry` (60-71): value, unit, source; `assumed` is true when the source starts with "assumed".

## Lines 92-122: `check_source` (read slowly; this is what makes the quote defensible)
A source must be either "assumed" or a real POC2 file line (103). It refuses a missing file (111-112) or a line
that does not exist (115-116), and for a number, the cited line must actually contain that number (117-122).
`_number_forms` (92-99) lets 2, 2.0 and 2 all match. So a quoted price cannot silently drift from its source.

## Lines 125-150: `load_inputs`
Reads `factory_inputs.yaml` section by section into `{"section.key": Entry}`, refusing an empty value, unit or
source (135-137) and checking each source (139).

## Lines 159-193: turning inputs into p10's settings
`p10_decisions` (159-185): robot speed, load/unload time, availability, price; wage and overhead; service cost;
simulator settings. `p10_floor` (188-193): the floor graph plus orders per hour, shift hours, shifts, working days.

## Lines 196-224: glue for the charger planner
`mean_trip_to_charger_s` (196-204): average one-way drive time from the work stations to the nearest charger.
`p06x_config` (207-224): the battery and policy inputs plus p10's result (robots, busy seconds per move, trip time).

## Lines 227-269: `build_quote`, the heart
1. 232-236: try fleet sizes, keep those that meet the target, pick the smallest (236). None -> clear error (234-235).
2. 237: cost for that fleet.
3. 240: busy seconds per move = utilisation x robots x 3600 / moves per hour.
4. 242-244: charger planner -> number of chargers.
5. 246-249: add charger capex; payback months = total capex / (net saving per year / 12); never if saving <= 0.

Today's page (`quote/factory-quote.md` 11-19): 2 robots, 1 charger, total capex ₹51,50,000, net saving
₹2,50,160 a year, payback 247.0 months. Check: 51,50,000 / (2,50,160 / 12) = 247.0. Ask: what drives that
number? (Labour saving ₹6,50,160 is eaten by ₹4,00,000 robot service a year; the business case in
`tools/business_case.py` tests 3 shifts and higher wages.)

## Lines 284-350: `render_page`
Deterministic Markdown, "no dates, no timings" (285). The red banner first (295-297: assumed prices, not a real
quote), then the answer table, fleet sizes tried, derived values, every input with its source (assumed ones in
bold, 338), and the "Not real yet" list (342-349).

## Lines 353-389: `build_page` and `main`
`build_page` adds the business-case section (353-358). `main` writes the page, or with `--check` compares it to
the saved one (375-381); any bad input prints one error line and exits 1 (372-374).

## Explain it back in one breath
Every input carries a unit and a checked source; the old fleet simulator picks the fewest robots that meet the
target and prices them, the old battery simulator picks the fewest chargers, this file adds charger cost and
payback, and writes one page that CI keeps up to date.
