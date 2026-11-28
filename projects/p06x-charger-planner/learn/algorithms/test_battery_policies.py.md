# Algorithm card: test_battery_policies.py

## 1. Purpose

Checks the physics and the policy rules by hand-worked numbers, so a wrong formula is caught before it changes a recommendation.

## 2. Inputs and outputs

- Input: fixed Battery and PolicyParams values from the test file.
- Output: pass or fail for each test, run by pytest with no skips.

## 3. Algorithm

1. Check task energy: 250 W for 120 s is 8.33 Wh. `test_battery_policies.py:test_task_energy_is_power_times_time_in_watt_hours`
2. Check that a charge with no gain takes no time. `test_battery_policies.py:test_charge_time_is_zero_when_no_gain`
3. Check the constant-power phase: 360 Wh at 600 W is 2160 s. `test_battery_policies.py:test_constant_power_phase_is_energy_over_power`
4. Check the taper against the closed form ln(10) / 4.5 hours from 0.8 to 1.0. `test_battery_policies.py:test_taper_phase_matches_closed_form`
5. Check the two phases add up across the knee. `test_battery_policies.py:test_charge_time_is_additive_across_the_knee`
6. Check that more charger power is never slower. `test_battery_policies.py:test_more_charger_power_is_never_slower`
7. Check each policy's rule at a chosen level and time. `test_battery_policies.py:test_threshold_charges_only_below_its_level`, `test_battery_policies.py:test_opportunity_charges_only_when_no_task_waits`, `test_battery_policies.py:test_scheduled_charges_only_inside_a_window`
8. Check that a critical battery charges under every policy. `test_battery_policies.py:test_critical_battery_charges_under_every_policy`

## 4. Parameters and decisions

- The test values are fixed to make the hand calculations easy; they are not the demo values.
- No skips and no tolerance wider than 1e-9 for exact formulas.

## 5. What breaks

- A test that changes with the formula would hide a bug; the closed-form and constant-phase checks compare to independent arithmetic.
- The taper check uses the default knee and taper values; if the defaults change the expected value must change with them.

## 6. Diagram

```mermaid
flowchart LR
    A[hand-worked case] --> B[function under test]
    B --> C{matches expected?}
    C -->|yes| D[pass]
    C -->|no| E[fail with values]
```
