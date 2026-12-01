"""Q28 robustness tests: seeded random inputs, plain Python, no new libraries.

Each seed is fixed, so a failure always comes back the same way. The pinned tests at the bottom are the
inputs the seeded probe (2026-11-29) found crashing, giving NaN, or making the simulators eat memory.
Run: python3 -m pytest projects/poc2-intralogistics-amr/tests/test_robustness_seeded.py -q
"""

from __future__ import annotations

import math
import random
import sys
from pathlib import Path

import pytest

POC2 = Path(__file__).resolve().parents[1]
for _p in (POC2 / "ros2_ws/src/amr_mission", POC2 / "ros2_ws/src/amr_bringup/launch", POC2 / "tools"):
    sys.path.insert(0, str(_p))

import factory_quote as fq  # noqa: E402
import zone_geometry as zg  # noqa: E402
from amr_mission import mission_logic as ml  # noqa: E402

SEEDS = (1, 7, 2026, 20261129)


# ---------- mission_logic: random outcome sequences ----------

@pytest.mark.parametrize("seed", SEEDS)
def test_random_outcome_sequences_keep_the_mission_rules(seed):
    rng = random.Random(seed)
    for _ in range(200):
        rules = ml.MissionRules(rng.randint(0, 4), rng.choice(ml.AFTER_LAST_RETRY_CHOICES))
        goals = tuple(rng.choice(("pick_up", "drop_off", "dock")) for _ in range(rng.randint(1, 5)))
        mission = ml.Mission(rules, goals=goals)
        records = 0
        while mission.state == "running":
            assert mission.current_goal == goals[mission.index]
            mission.record(rng.choice(list(ml.Outcome)), rng.randint(0, 999))
            records += 1
            assert records <= len(goals) * (rules.max_retries + 1), "a mission must end in bounded steps"
        assert mission.state in ("done", "failed")
        assert mission.current_goal is None
        assert len(mission.events) == records
        assert all(1 <= event.attempt <= rules.max_retries + 1 for event in mission.events)
        assert len(mission.completed) + len(mission.skipped) <= len(goals)
        if mission.state == "done":
            assert len(mission.completed) + len(mission.skipped) == len(goals)
        with pytest.raises(Exception):
            mission.record(ml.Outcome.SUCCEEDED)


def test_a_mission_with_no_goals_is_refused():
    # Pinned: Mission(goals=()) used to start "running" and current_goal raised IndexError.
    with pytest.raises(ValueError, match="at least one goal"):
        ml.Mission(ml.MissionRules(1, "abort_and_report"), goals=())


@pytest.mark.parametrize("bad", [".nan", ".inf", "-.inf"])
def test_a_station_with_a_nan_or_infinite_coordinate_is_refused(tmp_path, bad):
    # Pinned: float() read .nan as a number and Nav2 would have got a NaN goal.
    stations = "\n".join(f"  {g}: {{x: {bad if g == ml.STATION_GOALS[0] else 1.0}, y: 0.0, yaw: 0.0}}" for g in ml.STATION_GOALS)
    path = tmp_path / "mission.yaml"
    path.write_text(f"dock_id: home_dock\ncycles: 1\nstations:\n{stations}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="finite"):
        ml.load_mission_config(path)


# ---------- zone_geometry: random robot sizes and zone settings ----------

def _block(stop, slow, shape="front_rectangle", speed=50.0):
    return {"p2_3_slow_and_stop_zones": {"slow_distance_m": slow, "stop_distance_m": stop,
                                         "zone_shape": shape, "speed_zone_limit_percent": speed}}


@pytest.mark.parametrize("seed", SEEDS)
def test_random_zone_settings_give_finite_nested_zones_or_a_clear_error(seed):
    rng = random.Random(seed)
    for _ in range(300):
        stop = rng.choice([rng.uniform(-1, 3), math.nan, math.inf, 1e-9])
        slow = rng.choice([stop + rng.uniform(-0.5, 3), math.inf, math.nan])
        speed = rng.choice([rng.uniform(-10, 110), math.nan])
        try:
            params = zg.collision_zone_parameters(_block(stop, slow, rng.choice(zg.ZONE_SHAPES), speed))
        except ValueError:
            continue
        for zone in ("PolygonSlow", "PolygonStop"):
            text = str(params[zone])
            assert "nan" not in text and "inf" not in text
        slow_pts = zg.zone_points(slow, zg.safety_settings(_block(stop, slow))["shape"])
        stop_pts = zg.zone_points(stop, "front_rectangle")
        assert max(x for x, _ in stop_pts) < max(x for x, _ in slow_pts), "stop zone must end inside the slow zone"


@pytest.mark.parametrize("stop,slow", [(0.3, math.inf), (math.inf, math.inf), (math.nan, 1.0)])
def test_an_infinite_or_nan_zone_distance_is_refused(stop, slow):
    # Pinned: slow_distance_m .inf passed "0 < stop < slow" and Nav2 got [inf, inf] corners.
    with pytest.raises(ValueError):
        zg.safety_settings(_block(stop, slow))


def _sdf(tmp_path, length, pose_x="0"):
    path = tmp_path / f"m{abs(hash((length, pose_x)))}.sdf"
    path.write_text(
        f'<sdf><model><link name="base_link"><collision><pose>{pose_x} 0 0 0 0 0</pose>'
        f'<geometry><box><size>{length} 0.36 0.2</size></box></geometry></collision></link></model></sdf>',
        encoding="utf-8")
    return path


@pytest.mark.parametrize("seed", SEEDS)
def test_random_robot_sizes_give_a_finite_front_or_a_clear_error(tmp_path, seed):
    rng = random.Random(seed)
    for _ in range(20):
        length = rng.choice([rng.uniform(-1, 2), math.nan, math.inf, 0.0])
        pose_x = rng.choice([rng.uniform(-1, 1), math.nan])
        try:
            front = zg.robot_front_m(_sdf(tmp_path, length, pose_x))
        except ValueError:
            continue
        assert math.isfinite(front) and front > 0


@pytest.mark.parametrize("length,pose_x", [("nan", "0"), ("inf", "0"), ("0.5", "nan"), ("-0.3", "0.5")])
def test_a_nan_infinite_or_negative_robot_size_is_refused(tmp_path, length, pose_x):
    # Pinned: a NaN length passed "front <= 0" and every zone point became nan.
    with pytest.raises(ValueError):
        zg.robot_front_m(_sdf(tmp_path, length, pose_x))


# ---------- factory_quote: input ranges ----------

@pytest.fixture(scope="module")
def entries():
    return fq.load_inputs()


def _with(entries, key, value):
    changed = dict(entries)
    changed[key] = fq.Entry(key, value, entries[key].unit, "assumed")
    return changed


@pytest.mark.parametrize("seed", SEEDS)
def test_random_quote_inputs_give_a_sane_quote_or_a_clear_error(entries, seed):
    rng = random.Random(seed)
    keys = sorted(fq.INPUT_RANGES)
    for _ in range(12):
        key = rng.choice(keys)
        value = rng.choice([0, -1, 1e6, math.nan, math.inf, entries[key].value * rng.uniform(0.5, 1.5)])
        if fq.INPUT_RANGES[key][4] and math.isfinite(value):
            value = int(value)
        try:
            quote = fq.build_quote(_with(entries, key, value))
        except fq.InputError:
            continue
        assert quote.robots >= 1 and quote.chargers >= 1
        assert math.isfinite(quote.capex_total_inr) and quote.capex_total_inr >= 0
        assert quote.payback_months is None or (math.isfinite(quote.payback_months) and quote.payback_months > 0)


@pytest.mark.parametrize("key,value", [
    # Pinned: each of these made p10 or p06x build event lists until the PC ran out of memory (MemoryError
    # at the 2 GB cap the probe ran under; 8 GB and growing without the cap).
    ("fleet_search.sim_hours", 1e6), ("fleet_search.sim_hours", math.nan),
    ("site.shift_hours_per_day", math.nan), ("site.shifts_per_day", 1_000_000),
    # Pinned: these crashed with ZeroDivisionError, StatisticsError, math domain error or min() of nothing.
    ("robot.speed_m_per_s", 0), ("robot.availability", 0), ("battery.capacity_wh", 0),
    ("planner.replications", 0), ("dock.max_chargers", 0), ("battery.taper_end_fraction", -1),
    ("policy.threshold_to_soc", 1e6), ("fleet_search.random_seed", math.nan),
])
def test_out_of_range_quote_inputs_are_refused_by_name_before_any_simulator_runs(entries, key, value):
    with pytest.raises(fq.InputError, match=key.replace(".", r"\.")):
        fq.build_quote(_with(entries, key, value))


def test_shifts_longer_than_a_day_are_refused(entries):
    changed = _with(_with(entries, "site.shift_hours_per_day", 10), "site.shifts_per_day", 3)
    with pytest.raises(fq.InputError, match="more than a day"):
        fq.build_quote(changed)


def test_every_number_the_quote_reads_has_a_range(entries):
    numeric = {k for k, e in entries.items()
               if isinstance(e.value, (int, float)) and not isinstance(e.value, bool)}
    assert numeric == set(fq.INPUT_RANGES)
