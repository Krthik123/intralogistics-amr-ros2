# Factory quote: poc2-factory-16x10

> **ASSUMED PRICES, NOT A REAL QUOTE.** 33 of 39 inputs are assumed. The sourced prices are a marketplace list price and the legal minimum wage, not a vendor quote or a payroll. Replace them with a vendor quote and the buyer's figures before sending this to anyone.

Written by `tools/factory_quote.py` from `quote/factory_inputs.yaml` (POC2 ship-plan step 7). Robots: p10 fleet simulator. Chargers: p06x charger planner. Do not edit by hand; run `make quote`.

## Answer

| Item | Value |
|---|---|
| Robots needed | **2** |
| Chargers needed | **1** (threshold charging, 0.00 % of moves lost to charging) |
| Robot capex | ₹50,00,000 |
| Charger capex | ₹1,50,000 |
| **Total capex (one time)** | **₹51,50,000** |
| Labour saving per year | ₹6,50,160 |
| Running cost per year (robot service) | ₹4,00,000 |
| Net saving per year | ₹2,50,160 |
| **Payback** | **247.0 months** |

## Robots: fleet sizes tried

| Robots | Moves per hour | Mean utilisation | Unserved | Meets target |
|---|---|---|---|---|
| 1 | 44.5 | 76.9 % | 2 | no |
| 2 | 44.8 | 38.8 % | 0 | yes |

## Worked out from the inputs

| Value | Number | How |
|---|---|---|
| parts moves per year | 192,000 | orders_per_hour x shift hours x shifts x days (p10 cost.tasks_per_year) |
| busy seconds per move | 62.4 | p10 utilisation x robots x 3600 / moves per hour, for the chosen fleet |
| drive to charger, one way (s) | 34.3 | shortest aisle route from machine A and line B to the charger, averaged, / speed |
| shift length (s) | 28,800 | shift_hours_per_day x 3600 |

## Every input

| Input | Value | Unit | Source |
|---|---|---|---|
| `site.orders_per_hour` | 40 | part moves per hour (one move = machine A to line B) | **assumed: a small line fed one bin every 1.5 minutes; replace with the buyer's takt time (time per finished part)** |
| `site.shift_hours_per_day` | 8 | hours per shift | `quote/sources.md:10 OSH Code 2020 s.25(1)(a) eight hours in a day (second-hand host: PRS India copy)` |
| `site.shifts_per_day` | 2 | shifts per day | **assumed: two shifts; replace with the buyer's roster** |
| `site.working_days_per_year` | 300 | days per year | **assumed: six-day weeks less holidays** |
| `floor` | see the file | metres, floor coordinates = map frame + (8, 1) | `ros2_ws/src/amr_bringup/worlds/warehouse.sdf:36 floor 16 x 10 m; ros2_ws/src/amr_bringup/worlds/warehouse.sdf:83 shelves at y 1.5 and -1.5, x -5, -1, 3; tools/map_drive.py:19 aisle waypoints; ros2_ws/src/amr_mission/config/mission.yaml:10 stations (placeholders until ship-plan step 4); ros2_ws/src/amr_bringup/config/docking.yaml:29 charger dock pose (from the world's charger box, round 4)` |
| `robot.speed_m_per_s` | 0.5 | metres per second | `ros2_ws/src/amr_bringup/config/nav2_params.yaml:170 velocity_smoother max_velocity vx; a configured limit, not a measured average speed` |
| `robot.load_unload_s` | 20 | seconds per stop | **assumed: p10 coder default (projects/p10-amr-quote/contracts/decisions.yaml); POC2 has no load station yet** |
| `robot.availability` | 0.92 | fraction 0 to 1 of shift time a robot is up | **assumed: p10 coder default** |
| `robot.capex_per_amr_inr` | 2500000 | rupees per AMR, one time | `quote/sources.md:7 Virya AMR 10 list price, Bengaluru (second-hand: IndiaMART listing, not a quote)` |
| `labour.operator_wage_inr_per_hour` | 105 | rupees per paid hour | `quote/sources.md:8 central minimum wage, warehouse loading, unskilled, Area A, 840 per day / 8 h (second-hand host; a legal floor, not a payroll figure)` |
| `labour.overhead_factor` | 1.29 | multiplier on the wage (PF, ESI, bonus, leave) | `quote/sources.md:9 EPF 12 % + EDLI 0.5 % + ESI 3.25 % + leave 1/20 + bonus 8.33 % (ESI official; the rest second-hand)` |
| `labour.human_seconds_per_task` | 90 | seconds per part move by a person | **assumed: p10 coder default; time it on the buyer's floor** |
| `running.service_pct_of_capex_per_year` | 0.08 | fraction of robot capex per robot per year | **assumed: p10 coder default; a vendor service contract replaces it** |
| `fleet_search.sim_hours` | 8 | simulated hours per run | **assumed: one shift, p10 default** |
| `fleet_search.warmup_hours` | 0.5 | hours not counted at the start | **assumed: p10 default** |
| `fleet_search.peak_factor` | 1.5 | multiplier on orders_per_hour in the busiest hour | **assumed: p10 coder default** |
| `fleet_search.random_seed` | 1 | integer seed | **assumed: fixed so the page is the same on every run** |
| `fleet_search.max_robots` | 10 | robots, highest fleet size tried | **assumed: a factory this size will not need more** |
| `fleet_search.utilisation_target` | 0.8 | fraction 0 to 1, mean robot busy share allowed | **assumed: p10 coder default** |
| `battery.capacity_wh` | 600 | watt-hours usable | **assumed: p06x demo value (projects/p06x-charger-planner/contracts/decisions.yaml), not a datasheet** |
| `battery.drive_power_w` | 250 | watts while working | **assumed: p06x demo value** |
| `battery.idle_power_w` | 20 | watts while idle, queued or driving to the charger | **assumed: p06x demo value** |
| `battery.start_soc` | 0.95 | fraction 0 to 1 (state of charge, the share of the battery that is full) | **assumed: p06x demo value** |
| `battery.knee_soc` | 0.8 | fraction 0 to 1 where charging starts to slow | **assumed: p06x default** |
| `battery.taper_end_fraction` | 0.1 | fraction of charger power left at 100 % | **assumed: p06x default** |
| `battery.reserve_soc` | 0.1 | fraction 0 to 1 a robot keeps after a task | **assumed: p06x demo value** |
| `battery.critical_soc` | 0.05 | fraction 0 to 1 below which a robot must charge | **assumed: p06x demo value** |
| `dock.charger_power_w` | 1000 | watts per charger | **assumed: p06x demo value** |
| `dock.max_chargers` | 4 | chargers, highest count tried | **assumed: enough for a fleet of this size** |
| `dock.charger_capex_inr` | 150000 | rupees per charger, one time | **assumed: no vendor quote** |
| `policy.threshold_below_soc` | 0.25 | fraction 0 to 1 | **assumed: p06x default** |
| `policy.threshold_to_soc` | 0.95 | fraction 0 to 1 | **assumed: p06x default** |
| `policy.opportunity_below_soc` | 0.8 | fraction 0 to 1 | **assumed: p06x default** |
| `policy.opportunity_to_soc` | 0.95 | fraction 0 to 1 | **assumed: p06x default** |
| `policy.scheduled_window_starts_s` | [7200, 14400, 21600] | seconds from shift start | **assumed: p06x demo value (shift breaks)** |
| `policy.scheduled_window_length_s` | 1800 | seconds | **assumed: p06x demo value** |
| `policy.scheduled_to_soc` | 0.95 | fraction 0 to 1 | **assumed: p06x default** |
| `planner.loss_tolerance_pct` | 2 | percent of parts moves lost to charging, at most | **assumed: p06x demo value** |
| `planner.replications` | 5 | random seeds averaged | **assumed: p06x default** |

## Not real yet

- The AMR price is one marketplace list price and the wage is the central legal minimum (`quote/sources.md`); a vendor quote and the buyer's payroll replace both. Charger price and service share are still assumed.
- The factory is POC2's warehouse floor with machine A, line B and the charger at the mission placeholders; ship-plan step 4 sets the real stations.
- Speed is Nav2's configured top speed (0.5 m/s), not a speed measured over a whole mission.
- Both simulators are simple: no traffic between robots, no breakdowns, one part per move. The battery model is not from a datasheet (POC2's robot has no battery model).
- Charger service, electricity, installation, interest and tax are not counted. Payback is capex divided by net saving per month.
