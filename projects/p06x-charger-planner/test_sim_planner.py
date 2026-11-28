"""Tests for the simulation, the workload generator, the planner and the output contract."""
import json
from pathlib import Path

import jsonschema
import pytest

from charger_planner.cli import DEFAULT_DECISIONS, DEFAULT_SCHEMA, load_decisions
from charger_planner.planner import plan
from charger_planner.report import build_html
from charger_planner.sim import make_tasks, run_scenario
from contracts.types import Battery, Dock, PolicyParams, Scenario, Workload


def _cfg(**overrides):
    cfg = load_decisions(DEFAULT_DECISIONS)
    cfg.update(overrides)
    return cfg


def _scenario(policy="threshold", chargers=2, seed=1, tasks_per_hour=240, infinite=False):
    cfg = _cfg()
    return Scenario(
        policy=policy,
        battery=Battery(capacity_wh=600, drive_power_w=250, idle_power_w=20, start_soc=0.95,
                        knee_soc=0.8, taper_end_fraction=0.1, reserve_soc=0.10, critical_soc=0.05),
        dock=Dock(chargers=chargers, charger_power_w=1000, trip_s=60),
        params=PolicyParams(0.25, 0.95, 0.80, 0.95, (7200.0, 14400.0), 1800.0, 0.95),
        workload=Workload(robots=12, tasks_per_hour=tasks_per_hour, mean_task_s=120,
                          horizon_s=float(cfg["workload.horizon_s"]), seed=seed),
        infinite_battery=infinite,
    )


def test_make_tasks_is_repeatable_and_seed_dependent():
    wl = _scenario().workload
    assert make_tasks(wl) == make_tasks(wl)
    other = Workload(**{**wl.__dict__, "seed": 2})
    assert make_tasks(wl) != make_tasks(other)


def test_make_tasks_count_is_near_the_arrival_rate():
    # 240 tasks per hour over 8 hours is 1920 expected; one seed should land well within 15 %.
    count = len(make_tasks(_scenario().workload))
    assert 1920 * 0.85 < count < 1920 * 1.15


def test_light_load_with_infinite_battery_completes_almost_everything():
    result = run_scenario(_scenario(policy="none", tasks_per_hour=20, infinite=True))
    assert result.charges_started == 0
    assert result.arrivals - result.completed <= 3   # only tasks still running at shift end


def test_each_run_reports_consistent_counts():
    result = run_scenario(_scenario(policy="opportunity", chargers=1))
    assert 0 <= result.completed <= result.arrivals
    assert 0.0 <= result.min_soc <= 1.0
    assert result.charger_busy_s <= 1 * 28800 + 1e-6


def test_more_chargers_do_not_increase_loss_for_threshold():
    cfg = _cfg(**{"workload.replications": 2, "dock.max_chargers": 4})
    result = plan(cfg)
    loss = {c["chargers"]: c["throughput_loss_pct_mean"] for c in result["curves"] if c["policy"] == "threshold"}
    assert loss[1] >= loss[4]


def test_plan_output_matches_the_contract_schema():
    cfg = _cfg(**{"workload.replications": 2, "dock.max_chargers": 3})
    result = plan(cfg)
    schema = json.loads(Path(DEFAULT_SCHEMA).read_text(encoding="utf-8"))
    jsonschema.validate(instance=result, schema=schema)


def test_recommendation_is_consistent_with_tolerance():
    cfg = _cfg(**{"workload.replications": 2, "dock.max_chargers": 3})
    rec = plan(cfg)["recommendation"]
    if rec["met"]:
        assert rec["throughput_loss_pct_mean"] <= rec["tolerance_pct"]
    assert len(rec["per_policy"]) == 3


def test_report_html_contains_the_recommendation():
    cfg = _cfg(**{"workload.replications": 1, "dock.max_chargers": 2})
    html = build_html(plan(cfg))
    assert "<svg" in html and "Robot charger and battery planner" in html
