# Factory quote: poc2-plant-31x16

> **ASSUMED PRICES, NOT A REAL QUOTE.** 33 of 39 inputs are assumed. The sourced prices are a marketplace list price and the legal minimum wage, not a vendor quote or a payroll. Replace them with a vendor quote and the buyer's figures before sending this to anyone.

Written by `tools/factory_quote.py` from `quote/factory_inputs.yaml` (POC2 ship-plan step 7). Robots: p10 fleet simulator. Chargers: p06x charger planner. Do not edit by hand; run `make quote`.

## Answer

| Item | Value |
|---|---|
| Robots needed | **3** |
| Chargers needed | **1** (threshold charging, 1.43 % of moves lost to charging) |
| Robot capex | ₹75,00,000 |
| Charger capex | ₹1,50,000 |
| **Total capex (one time)** | **₹76,50,000** |
| Labour saving per year | ₹6,50,160 |
| Running cost per year (robot service) | ₹6,00,000 |
| Net saving per year | ₹50,160 |
| **Payback** | **1830.1 months** |

## When an AMR pays off in an Indian factory

Every row below is a full run of this quote tool with only the named inputs changed (`quote/scenarios.yaml`, run by `tools/business_case.py`). The robot and charger counts are worked out again for each row. The target payback is 36 months (assumed). Each row changes only one input from the base quote above.

| Scenario | Robots | Chargers | Labour saving / year | Net saving / year | Payback (months) |
|---|---|---|---|---|---|
| Base: 2 shifts, 6 days, legal minimum, list price | 3 | 1 | ₹6,50,160 | ₹50,160 | 1830 |
| 1 shift | 3 | 2 | ₹3,25,080 | -₹2,74,920 | never |
| 3 shifts | 3 | 1 | ₹9,75,240 | ₹3,75,240 | 245 |
| 7 days a week | 3 | 1 | ₹7,58,520 | ₹1,58,520 | 579 |
| average factory worker (ASI 2024-25) | 3 | 1 | ₹5,28,960 | -₹71,040 | never |
| above minimum, ASI pay per person engaged (upper bound) | 3 | 1 | ₹8,87,539 | ₹2,87,539 | 319 |
| robot price -20 % | 3 | 1 | ₹6,50,160 | ₹1,70,160 | 434 |
| robot price -40 % | 3 | 1 | ₹6,50,160 | ₹2,90,160 | 192 |

**Payback in months for every combination** (rows: shifts and days; columns: wage and robot price, min wage = legal minimum (central, Area A); ASI average = average factory worker (ASI 2024-25); ASI upper = above minimum, ASI pay per person engaged (upper bound); **bold** = within 36 months).

| Shifts, days | min wage, list | min wage, -20 % | min wage, -40 % | ASI average, list | ASI average, -20 % | ASI average, -40 % | ASI upper, list | ASI upper, -20 % | ASI upper, -40 % |
|---|---|---|---|---|---|---|---|---|---|
| 1, 6 days | never | never | never | never | never | never | never | never | 688 |
| 1, 7 days | never | never | 2991 | never | never | never | never | 2004 | 365 |
| 2, 6 days | 1830 | 434 | 192 | never | 1507 | 330 | 319 | 181 | 106 |
| 2, 7 days | 579 | 265 | 140 | 5362 | 538 | 217 | 211 | 133 | 83 |
| 3, 6 days | 245 | 149 | 91 | 475 | 235 | 129 | 126 | 87 | 57 |
| 3, 7 days | 171 | 112 | 72 | 282 | 166 | 99 | 96 | 69 | 47 |

**Break-even employer cost per worked hour** (wage x overhead) for each shift pattern. Below the first number the robots never pay back; at the second they pay back in the target months. For comparison, the employer cost per worked hour of each wage: legal minimum (central, Area A) Rs 135; average factory worker (ASI 2024-25) Rs 110; above minimum, ASI pay per person engaged (upper bound) Rs 185.

| Shifts, days | Hours of work saved / year | Never pays back below (list) | 36-month payback at (list) | Never pays back below (-20 %) | 36-month payback at (-20 %) | Never pays back below (-40 %) | 36-month payback at (-40 %) |
|---|---|---|---|---|---|---|---|
| 1, 6 days | 2,400 | Rs 250 | Rs 1333 | Rs 200 | Rs 1075 | Rs 150 | Rs 817 |
| 1, 7 days | 2,800 | Rs 214 | Rs 1143 | Rs 171 | Rs 921 | Rs 129 | Rs 700 |
| 2, 6 days | 4,800 | Rs 125 | Rs 656 | Rs 100 | Rs 527 | Rs 75 | Rs 398 |
| 2, 7 days | 5,600 | Rs 107 | Rs 562 | Rs 86 | Rs 452 | Rs 64 | Rs 341 |
| 3, 6 days | 7,200 | Rs 83 | Rs 438 | Rs 67 | Rs 351 | Rs 50 | Rs 265 |
| 3, 7 days | 8,400 | Rs 71 | Rs 375 | Rs 57 | Rs 301 | Rs 43 | Rs 227 |

**Break-even shift count**: the fewest shifts per day (of 1, 2, 3) that pay back within 36 months.

| Wage | Days | robot price list | robot price -20 % | robot price -40 % |
|---|---|---|---|---|
| legal minimum (central, Area A) | 6 days | none | none | none |
| legal minimum (central, Area A) | 7 days | none | none | none |
| average factory worker (ASI 2024-25) | 6 days | none | none | none |
| average factory worker (ASI 2024-25) | 7 days | none | none | none |
| above minimum, ASI pay per person engaged (upper bound) | 6 days | none | none | none |
| above minimum, ASI pay per person engaged (upper bound) | 7 days | none | none | none |

### What this says

- **At the base quote it does not pay off within the 36-month target.** 3 robots and 1 charger cost ₹76,50,000; they save 4,800 hours of human work a year, worth ₹6,50,160 at the legal minimum, while robot service costs ₹6,00,000 a year. Payback: 1830 months.
- **Why: the robots replace about one person per shift.** 40 moves an hour x 90 s a move = 1.0 person-hours of work per hour, so 3 robots costing ₹76,50,000 replace about one worker per shift.
- **The legal minimum is not a low guess.** The official average factory worker (ASI 2024-25) costs Rs 110 per worked hour against Rs 135 at the Area A legal minimum, so payback at average pay is never months, worse than the base.
- **Running all day helps most.** 3 shifts, 350 days at the legal minimum: 171 months at list price, 72 months at -40 %.
- **Where it works.** At the upper-bound pay (above minimum, ASI pay per person engaged (upper bound), Rs 185 per worked hour), 3 shifts and 350 days: 96 months at list price, 47 months at -40 %. Still beyond the 36-month target.
- **Break-even at the base pattern (2 shifts, 6 days, list price):** employer cost of Rs 125 per worked hour to ever pay back, Rs 656 for a 36-month payback.
- **What would change the answer** (not in these scenarios): more moves per hour for the same robots (the fleet is 80 % busy), a cheaper robot class than a 1 t tug, a lower service share than 8 % of capex a year, or replacing work that is paid more than a parts mover. Payback here ignores interest, tax and electricity.

### Scenario inputs

| Input | Value | Unit | Source |
|---|---|---|---|
| `target_payback_months` | 36 | months, the payback a buyer accepts | **assumed: a common 2-3 year hurdle for factory automation; replace with the buyer's own** |
| `shifts_per_day` | 1, 2, 3 | shifts of 8 h per day | **assumed: what-if range asked by the round 4 brief; 3 x 8 h = 24 h, the most a day holds** |
| `working_days.six_day` | 300 | days per year, six-day weeks less holidays | **assumed: the quote's own working_days_per_year (factory_inputs.yaml), kept as the base** |
| `working_days.seven_day` | 350 | days per year, seven-day weeks less the same share of holidays | **assumed: 300 x 7 / 6. People still work at most six days a week (OSH Code s.26, quote/sources.md line 22), so a 7-day line needs relief staff; the robots do not** |
| `wages.legal_minimum.wage_inr_per_hour` | 105 | rupees per paid hour | `quote/sources.md:8 central minimum wage, warehouse loading, unskilled, Area A (second-hand host; a legal floor)` |
| `wages.legal_minimum.overhead_factor` | 1.29 | multiplier (PF, EDLI, ESI, leave, bonus) | `quote/sources.md:9 the quote's base overhead` |
| `wages.asi_average_worker.wage_inr_per_hour` | 95 | rupees per worked hour, leave and bonus included | `quote/sources.md:33 ASI 2024-25 wages per worker 228037 / (300 x 8) (official MoSPI)` |
| `wages.asi_average_worker.overhead_factor` | 1.16 | multiplier (PF, EDLI, ESI only) | `quote/sources.md:35 ASI wages already include leave and bonus` |
| `wages.asi_emoluments_per_person.wage_inr_per_hour` | 159.4 | rupees per worked hour, leave and bonus included | `quote/sources.md:34 ASI 2024-25 emoluments per person engaged 382451 / (300 x 8) (official MoSPI; includes supervisors and managers)` |
| `wages.asi_emoluments_per_person.overhead_factor` | 1.16 | multiplier (PF, EDLI, ESI only) | `quote/sources.md:35 ASI emoluments already include leave and bonus` |
| `robot_price_factors` | 1, 0.8, 0.6 | share of the list price (1.0 = list, 0.8 = -20 %, 0.6 = -40 %) | **assumed: what-if cuts asked by the round 4 brief, not a vendor offer** |

## Robots: fleet sizes tried

| Robots | Moves per hour | Mean utilisation | Unserved | Meets target |
|---|---|---|---|---|
| 1 | 18.0 | 100.0 % | 199 | no |
| 2 | 37.3 | 100.0 % | 56 | no |
| 3 | 44.9 | 80.0 % | 0 | yes |

## Worked out from the inputs

| Value | Number | How |
|---|---|---|
| parts moves per year | 192,000 | orders_per_hour x shift hours x shifts x days (p10 cost.tasks_per_year) |
| busy seconds per move | 192.5 | p10 utilisation x robots x 3600 / moves per hour, for the chosen fleet |
| drive to charger, one way (s) | 104.2 | shortest aisle route from machine A and line B to the charger, averaged, / speed |
| charger simulation length (s) | 57,600 | shift_hours_per_day x shifts_per_day x 3600 (shifts back to back) |

## Every input

| Input | Value | Unit | Source |
|---|---|---|---|
| `site.orders_per_hour` | 40 | part moves per hour (one move = machine A to line B) | **assumed: a small line fed one bin every 1.5 minutes; replace with the buyer's takt time (time per finished part)** |
| `site.shift_hours_per_day` | 8 | hours per shift | `quote/sources.md:10 OSH Code 2020 s.25(1)(a) eight hours in a day (second-hand host: PRS India copy)` |
| `site.shifts_per_day` | 2 | shifts per day | **assumed: two shifts; replace with the buyer's roster** |
| `site.working_days_per_year` | 300 | days per year | **assumed: six-day weeks less holidays** |
| `floor` | see the file | metres, floor coordinates = world + (15.5, 8) | `ros2_ws/src/amr_bringup/maps/plant.yaml:4 map origin -15.5, -8 and ros2_ws/src/amr_bringup/maps/plant.yaml:3 0.05 m cells (620 x 320 px = 31 x 16 m); ros2_ws/src/amr_bringup/config/factory_stations.yaml:10 stations rm_1 .. line_2_in (lines 10-17); ros2_ws/src/amr_bringup/worlds/make_plant.py:24 machines; ros2_ws/src/amr_bringup/worlds/make_plant.py:32 rack rows; ros2_ws/src/amr_bringup/config/docking.yaml:29 charger dock pose` |
| `robot.speed_m_per_s` | 0.21 | metres per second, measured average over whole legs (turns, alignment and safety slow-downs included) | `quote/measured-speed-2026-12-03.md:5 live run of the 5 parts flows on the plant, 86.1 m in 412.7 s (the 0.5 m/s velocity limit in nav2_params.yaml is a cap, not this)` |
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
- The factory is POC2's plant v2 (31 x 16 m): 5 pick stations, 3 drop points and charger_1 from `factory_stations.yaml` and `docking.yaml`; the lanes between them are drawn by hand, and p10 picks any pick-drop pair, not only the 5 parts flows.
- Speed is the average measured over 8 legs of the parts flows in the simulator (0.21 m/s, `quote/measured-speed-2026-12-03.md`), with the simulator's workers and forklift; a real floor with more traffic is slower, a tuned robot faster.
- Both simulators are simple: no traffic between robots, no breakdowns, one part per move. The battery model is not from a datasheet (POC2's robot has no battery model).
- Charger service, electricity, installation, interest and tax are not counted. Payback is capex divided by net saving per month.
