"""Tests for the battery maths and the charging-policy rules."""
import math

import pytest

from charger_planner.battery import charge_time_s, task_energy_wh
from charger_planner.policies import charge_target, window_open, wants_charge
from contracts.types import Battery, PolicyParams


def _battery(critical=0.05, reserve=0.10):
    return Battery(capacity_wh=600, drive_power_w=250, idle_power_w=20, start_soc=0.95,
                   knee_soc=0.8, taper_end_fraction=0.1, reserve_soc=reserve, critical_soc=critical)


def _params():
    return PolicyParams(threshold_below_soc=0.25, threshold_to_soc=0.95,
                        opportunity_below_soc=0.80, opportunity_to_soc=0.95,
                        window_starts_s=(7200.0, 14400.0), window_length_s=1800.0,
                        scheduled_to_soc=0.95)


def test_task_energy_is_power_times_time_in_watt_hours():
    # 250 W for 120 s is 250 * 120 / 3600 = 8.333 Wh
    assert task_energy_wh(250, 120) == pytest.approx(8.3333, rel=1e-4)


def test_charge_time_is_zero_when_no_gain():
    assert charge_time_s(0.5, 0.5, 600, 1000) == 0.0
    assert charge_time_s(0.9, 0.5, 600, 1000) == 0.0


def test_constant_power_phase_is_energy_over_power():
    # 0.2 -> 0.8 is 0.6 of 600 Wh = 360 Wh at 600 W: 0.6 h = 2160 s
    assert charge_time_s(0.2, 0.8, 600, 600) == pytest.approx(2160.0, rel=1e-9)


def test_taper_phase_matches_closed_form():
    # 0.8 -> 1.0 at charger power equal to capacity: integral of 1/(1 - 4.5 (s - 0.8)) ds
    # equals ln(1 / 0.1) / 4.5 hours.
    expected = math.log(1 / 0.1) / 4.5 * 3600
    assert charge_time_s(0.8, 1.0, 600, 600) == pytest.approx(expected, rel=1e-9)


def test_charge_time_is_additive_across_the_knee():
    whole = charge_time_s(0.2, 1.0, 600, 1000)
    parts = charge_time_s(0.2, 0.8, 600, 1000) + charge_time_s(0.8, 1.0, 600, 1000)
    assert whole == pytest.approx(parts, rel=1e-9)


@pytest.mark.parametrize("soc_low, soc_high", [(0.1, 0.5), (0.5, 0.9), (0.85, 0.99)])
def test_more_charger_power_is_never_slower(soc_low, soc_high):
    assert charge_time_s(soc_low, soc_high, 600, 2000) < charge_time_s(soc_low, soc_high, 600, 1000)


def test_threshold_charges_only_below_its_level():
    b, p = _battery(), _params()
    assert wants_charge("threshold", 0.20, False, 0, b, p)
    assert not wants_charge("threshold", 0.30, False, 0, b, p)


def test_opportunity_charges_only_when_no_task_waits():
    b, p = _battery(), _params()
    assert wants_charge("opportunity", 0.70, False, 0, b, p)
    assert not wants_charge("opportunity", 0.70, True, 0, b, p)
    assert not wants_charge("opportunity", 0.90, False, 0, b, p)


def test_scheduled_charges_only_inside_a_window():
    b, p = _battery(), _params()
    assert window_open(7300, p)
    assert not window_open(9500, p)
    assert wants_charge("scheduled", 0.60, True, 7300, b, p)
    assert not wants_charge("scheduled", 0.60, True, 9500, b, p)


def test_critical_battery_charges_under_every_policy():
    b, p = _battery(), _params()
    for policy in ("threshold", "opportunity", "scheduled", "none"):
        assert wants_charge(policy, 0.02, True, 9500, b, p)


def test_charge_targets_per_policy():
    p = _params()
    assert charge_target("threshold", p) == 0.95
    assert charge_target("scheduled", p) == 0.95
    with pytest.raises(ValueError):
        charge_target("magic", p)
