# Algorithm card: charger_planner/policies.py

## 1. Purpose

Holds the rules that decide when an idle robot drives to a charger and how far it charges, one rule per policy.

## 2. Inputs and outputs

- wants_charge: policy name, state of charge (fraction 0 to 1), whether a task is waiting (bool), time in seconds from shift start, Battery and PolicyParams; returns bool.
- window_open: time in seconds and PolicyParams; returns bool.
- charge_target: policy name and PolicyParams; returns the fraction the robot charges up to.

## 3. Algorithm

1. A robot below critical_soc always wants to charge, whatever the policy. This is a safety override. `charger_planner/policies.py:wants_charge`
2. Threshold: charge when state of charge is below threshold_below_soc (0.25). It ignores the queue of tasks. `charger_planner/policies.py:wants_charge`
3. Opportunity: charge when the robot is idle, no task is waiting, and state of charge is below opportunity_below_soc (0.80). It charges in gaps. `charger_planner/policies.py:wants_charge`
4. Scheduled: charge only while a window is open and state of charge is below scheduled_to_soc. A window is the interval from a start time for window_length_s seconds. `charger_planner/policies.py:window_open`
5. Each policy names a target level it charges to. `charger_planner/policies.py:charge_target`
6. The baseline "none" never charges unless critical, and it charges to threshold_to_soc. `charger_planner/policies.py:charge_target`

## 4. Parameters and decisions

- threshold_below_soc 0.25, threshold_to_soc 0.95: assumptions. Set in contracts/decisions.yaml policy.*.
- opportunity_below_soc 0.80, opportunity_to_soc 0.95: assumptions.
- scheduled_window_starts_s [7200, 14400, 21600], scheduled_window_length_s 1800: user inputs, for example shift breaks.
- critical_soc 0.05: user rule, battery.critical_soc.

## 5. What breaks

- threshold too low (for example 0.10): robots run close to empty before charging, so the reserve rule forces them to queue at the charger at the worst time.
- opportunity below too high: robots leave the work area for short top-ups, and every trip costs two travel times.
- scheduled windows too short: robots that are busy when a window opens miss it and run down until critical.
- policy name not in the list: raises an error rather than silently never charging.

## 6. Diagram

```mermaid
flowchart TD
    A[idle robot] --> B{soc below critical?}
    B -->|yes| G[go charge]
    B -->|no| C{policy}
    C -->|threshold| D[soc below threshold?]
    C -->|opportunity| E[no task waiting and soc below level?]
    C -->|scheduled| F[window open and soc below level?]
    D -->|yes| G
    E -->|yes| G
    F -->|yes| G
    D -->|no| H[take a task or wait]
    E -->|no| H
    F -->|no| H
```
