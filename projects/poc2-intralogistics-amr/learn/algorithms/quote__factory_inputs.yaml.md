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
3. The floor is placed in the p10 frame: floor = world + (15.5, 8) metres (plant v2, 2026-12-03). Why: the plant map frame equals the world frame, and the p10 floor needs positive numbers from the south-west corner of the 31 x 16 m map, world (-15.5, -8). `tools/factory_quote.py:p10_floor`
4. Every station sits exactly on a lane (p10 counts a point within 0.05 m as on it): the 5 pick stations (rm_1, rm_2, cnc_1_out, cnc_2_out, press_out) and 3 drop points (conv_in, line_1_in, line_2_in) from `factory_stations.yaml`, rm_1 and rm_2 on two short stubs off the rack aisle; charger_1 at the docking.yaml dock pose, world (-13.5, 6.15) = floor (2.0, 14.15), at the north end of the CHARGE lane. `tools/factory_quote.py:p10_floor`
5. Site, robot, labour and fleet-search values go to p10; battery, dock, policy and planner values go to p06x. `tools/factory_quote.py:p06x_config`

## 4. Parameters and decisions

- **Sourced (2 of 39):** the floor (stations from `factory_stations.yaml`, machines and racks from `make_plant.py`, map size from `plant.yaml`, charger from `docking.yaml`; the lanes are drawn by hand) and `robot.speed_m_per_s` 0.21 m/s, the average measured over 8 legs of the parts flows (`quote/measured-speed-2026-12-03.md:5`; the 0.5 m/s in `nav2_params.yaml` is only a cap).
- **Cited from `quote/sources.md` (4 of 39, round 3):** robot Rs 25,00,000 (one IndiaMART list price, second-hand), wage Rs 105/hour (central legal minimum for warehouse loading, 840 a day / 8 h, second-hand host), overhead 1.29 (EPF + EDLI + ESI + leave + bonus; only ESI read from the official page), 8-hour shift (OSH Code 2020 s.25, second-hand host). The tool checks the cited `sources.md` line holds the number, the same check as a POC2 file line.
- **Assumed (33 of 39):** 40 part moves an hour, two shifts, 300 days; charger Rs 1,50,000; service 8 % of capex a year; battery 600 Wh, 250 W working, 20 W idle (p06x demo values; POC2's robot model has no battery); 2 % loss tolerance.
- Scenario overrides (shifts, days, wage, robot price) live in `quote/scenarios.yaml`, never here: this file stays the base quote.
- The stations are the plant v2 stations; p10 sends any pick to any drop, not only the 5 parts flows, so the mean leg is a little longer than the real flows.
- Karthik decides: the real order rate and the prices, once a buyer or vendor gives them.

## 5. What breaks

- A value changed without its source: if the source is a file line, the tool refuses ("does not contain the value"); if assumed, nothing checks it.
- A station moved off every aisle far from the others: p10 joins it by a straight line that may cross a shelf (p10 ignores shelves when routing), so drive times come out short.
- `fleet_search.random_seed` changed: the robot count can change, and the pinned test numbers fail by design.
- Orders per hour above what `max_robots` can serve: the quote stops with "no fleet ... meets the target".

## 6. Diagram

```mermaid
flowchart LR
    W["factory_stations.yaml, make_plant.py"] -->|floor, stations| F["floor entry"]
    M["mission.yaml, docking.yaml"] -->|stations, charger| F
    N["measured-speed-2026-12-03.md:5"] -->|0.21 m/s| R["robot.speed"]
    S["quote/sources.md"] -->|AMR price, wage, overhead, shift| P["4 cited entries"]
    A["assumed values"] -->|charger, orders, battery| X["33 assumed entries"]
    P --> T
    F --> T["factory_quote.py"]
    R --> T
    X --> T
    T -->|warning lists assumed| Q["factory-quote.md"]
```
