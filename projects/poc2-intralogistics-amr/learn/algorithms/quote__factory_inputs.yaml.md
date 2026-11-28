# Algorithm card: quote/factory_inputs.yaml

## 1. Purpose

Hold every number the factory quote uses, each with its unit and where it came from. It keeps the honest line between what POC2 really knows (its floor, its stations, Nav2's top speed) and what is a guess (every price, the order rate, the battery).

## 2. Inputs and outputs

- Read by: `tools/factory_quote.py` (`make quote`).
- Shape: sections (`site`, `floor`, `robot`, `labour`, `running`, `fleet_search`, `battery`, `dock`, `policy`, `planner`), each entry `{value, unit, source}`. The `floor` section is one entry whose value is a whole p10 floor (aisles, stations, chargers, shelves).
- Source forms: `<POC2 file>:<line> ...` (checked by the tool) or `assumed: ...` (listed on the page as assumed).
- Units: in each entry's `unit`.

## 3. Algorithm

This file has no code; the steps are how the tool uses it.

1. Every entry is read and must have all three fields. `tools/factory_quote.py:load_inputs`
2. Sourced entries are checked against the cited line; assumed ones are counted for the warning at the top of the page. `tools/factory_quote.py:check_source`
3. The floor is placed in the p10 frame: floor = POC2 map frame + (8, 1) metres. Why: the map starts where the robot starts, world (0, -4), and the p10 floor needs positive numbers from the south-west corner of the 16 x 10 m hall, world (-8, -5). `tools/factory_quote.py:p10_floor`
4. Machine A (pick-up) sits on the south aisle at map (2, 0); line B (drop-off) at map (-2, 1.5) is off the aisle, so p10 joins it to the nearest aisle point with a straight line; the charger is at the docking.yaml dock pose, map (-5.95, 8.0) = floor (2.05, 9), on the north aisle (moved from the old placeholder map (6, 0) in round 4; the drive to the charger rose from 12.4 s to 34.3 s, every rupee figure stayed the same). `tools/factory_quote.py:p10_floor`
5. Site, robot, labour and fleet-search values go to p10; battery, dock, policy and planner values go to p06x. `tools/factory_quote.py:p06x_config`

## 4. Parameters and decisions

- **Sourced (2 of 39):** the floor (walls, shelves, aisles, stations, charger from `warehouse.sdf`, `map_drive.py`, `mission.yaml`, `docking.yaml`) and `robot.speed_m_per_s` 0.5 m/s from `nav2_params.yaml:170` (a configured limit, not a measured speed).
- **Cited from `quote/sources.md` (4 of 39, round 3):** robot Rs 25,00,000 (one IndiaMART list price, second-hand), wage Rs 105/hour (central legal minimum for warehouse loading, 840 a day / 8 h, second-hand host), overhead 1.29 (EPF + EDLI + ESI + leave + bonus; only ESI read from the official page), 8-hour shift (OSH Code 2020 s.25, second-hand host). The tool checks the cited `sources.md` line holds the number, the same check as a POC2 file line.
- **Assumed (33 of 39):** 40 part moves an hour, two shifts, 300 days; charger Rs 1,50,000; service 8 % of capex a year; battery 600 Wh, 250 W working, 20 W idle (p06x demo values; POC2's robot model has no battery); 2 % loss tolerance.
- Scenario overrides (shifts, days, wage, robot price) live in `quote/scenarios.yaml`, never here: this file stays the base quote.
- The station positions are mission placeholders; ship-plan step 4 (turn the warehouse into a factory) sets the real ones, then this file changes.
- Karthik decides: the real order rate and the prices, once a buyer or vendor gives them.

## 5. What breaks

- A value changed without its source: if the source is a file line, the tool refuses ("does not contain the value"); if assumed, nothing checks it.
- A station moved off every aisle far from the others: p10 joins it by a straight line that may cross a shelf (p10 ignores shelves when routing), so drive times come out short.
- `fleet_search.random_seed` changed: the robot count can change, and the pinned test numbers fail by design.
- Orders per hour above what `max_robots` can serve: the quote stops with "no fleet ... meets the target".

## 6. Diagram

```mermaid
flowchart LR
    W["warehouse.sdf, map_drive.py"] -->|floor, aisles| F["floor entry"]
    M["mission.yaml, docking.yaml"] -->|stations, charger| F
    N["nav2_params.yaml:170"] -->|0.5 m/s| R["robot.speed"]
    S["quote/sources.md"] -->|AMR price, wage, overhead, shift| P["4 cited entries"]
    A["assumed values"] -->|charger, orders, battery| X["33 assumed entries"]
    P --> T
    F --> T["factory_quote.py"]
    R --> T
    X --> T
    T -->|warning lists assumed| Q["factory-quote.md"]
```
