# Algorithm card: charger_planner/battery.py

## 1. Purpose

Turns the physics of a battery into numbers the simulation can use: how much energy a task uses, how much a robot loses while waiting, and how many seconds a charge takes.

## 2. Inputs and outputs

- task_energy_wh: drive power in watts (250), task duration in seconds (120); returns watt-hours (8.33).
- idle_drain_wh: idle power in watts (20), duration in seconds; returns watt-hours.
- charge_time_s: start and end charge as fractions 0 to 1 (0.2, 0.95), capacity in watt-hours (600), charger power in watts (1000), knee fraction (0.8), taper end fraction (0.1); returns seconds.

## 3. Algorithm

1. Energy is power times time. Convert seconds to hours by dividing by 3600, so a 250 W task of 120 s uses 250 x 120 / 3600 = 8.33 Wh. `charger_planner/battery.py:task_energy_wh`
2. Idle loss uses the same rule with the idle power. `charger_planner/battery.py:idle_drain_wh`
3. Below the knee, the charger delivers full power, so the time to add a fraction of capacity is that energy divided by power. `charger_planner/battery.py:charge_time_s`
4. Above the knee, the charge power falls in a straight line from full power at the knee to taper_end_fraction at 100 %. Charge time is the integral of capacity divided by power over state of charge, which is a logarithm, so the taper is computed exactly rather than by stepping. `charger_planner/battery.py:charge_time_s`
5. Add the constant-power time and the taper time, then convert hours to seconds. `charger_planner/battery.py:charge_time_s`

## 4. Parameters and decisions

- knee_soc (0.8): where charging slows. Assumption; replace with the cell datasheet. Set in contracts/decisions.yaml battery.knee_soc.
- taper_end_fraction (0.1): charge power at 100 % as a share of charger power. Assumption. Set in battery.taper_end_fraction.
- capacity_wh, drive_power_w, idle_power_w: user inputs, set in contracts/decisions.yaml.
- The 3600 conversion and the linear taper shape are physics or model choices, not tunables.

## 5. What breaks

- knee too low: the taper starts early, so the model charges slowly over more of the range; charger time is overstated and the recommended count may be too large. Knee too high: the opposite, charger time is understated and the count may be too small.
- taper end too high: the model says the last 10 % charges quickly; real cells hold the robot at the charger longer, so queues are understated.
- charger power at zero or below: division by zero; the code raises an error rather than returning a number.
- knee at 1 or above: the taper has no width; the code rejects it.
- The model has no C-rate limit and no temperature effect, so a charger much stronger than the battery accepts is over-credited.

## 6. Diagram

```mermaid
flowchart LR
    A[SOC from to] --> B{below knee?}
    B -->|yes| C[constant power time]
    B -->|no| D[taper power falls linearly]
    C --> E[add integrals]
    D --> E
    E --> F[seconds]
```
