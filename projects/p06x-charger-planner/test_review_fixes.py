"""Tests for the CodeRabbit findings fixed in this copy (POC2 backlog Q12, 2026-11-29).

Each test builds a tiny scenario with a hand-written task list, so the expected numbers can be worked out by hand.
"""
import json

import jsonschema
import pytest

import charger_planner.sim as sim
from charger_planner.cli import DEFAULT_DECISIONS, DEFAULT_SCHEMA, load_decisions
from charger_planner.planner import plan, recorded_inputs
from charger_planner.report import build_html
from contracts.types import Battery, Dock, PolicyParams, Scenario, Workload

NEVER = 0.0  # a threshold no charge level is below


def _scenario(policy="threshold", robots=1, chargers=1, start_soc=0.5, idle_w=360.0, drive_w=360.0,
              trip_s=60.0, horizon_s=1000.0, below=NEVER, critical=NEVER, windows=(), window_len=1800.0):
    """A 100 Wh robot: 360 W is 0.1 Wh per second, so 300 s of idle or driving costs 30 Wh."""
    return Scenario(
        policy=policy,
        battery=Battery(capacity_wh=100, drive_power_w=drive_w, idle_power_w=idle_w, start_soc=start_soc,
                        knee_soc=0.8, taper_end_fraction=0.1, reserve_soc=0.10, critical_soc=critical),
        dock=Dock(chargers=chargers, charger_power_w=1000, trip_s=trip_s),
        params=PolicyParams(below, 0.95, NEVER, 0.95, tuple(windows), window_len, 0.95),
        workload=Workload(robots=robots, tasks_per_hour=1, mean_task_s=60, horizon_s=horizon_s, seed=0),
    )


def _run(monkeypatch, scenario, tasks):
    monkeypatch.setattr(sim, "make_tasks", lambda workload: list(tasks))
    return sim.run_scenario(scenario)


def test_a_task_is_judged_on_the_charge_left_after_idling(monkeypatch):
    # 50 Wh at the start, 300 s idle drains 30 Wh: 20 Wh left. The 30 Wh task would end at -10 Wh,
    # below the 10 Wh reserve, so the robot charges first instead of taking it on the old 50 Wh figure.
    result = _run(monkeypatch, _scenario(), [(300.0, 300.0)])
    assert result.min_soc >= 0.0
    assert result.charges_started == 1


def test_a_task_no_full_charge_can_carry_is_dropped_not_chased_forever(monkeypatch):
    # 1200 s of driving is 120 Wh; a 95 % charge minus the 10 % reserve leaves 85 Wh. The task can never run.
    # Before the fix every robot shuttled to the charger behind it and the 60 s task after it never ran.
    result = _run(monkeypatch, _scenario(start_soc=0.95), [(10.0, 1200.0), (20.0, 60.0)])
    assert result.unservable_tasks == 1
    assert result.completed == 1


def test_an_impossible_task_with_zero_trip_and_no_drain_ends(monkeypatch):
    # trip_s 0 and no idle drain: charge and return happened at one instant, so the old loop never ended.
    scenario = _scenario(start_soc=0.95, idle_w=0.0, trip_s=0.0)
    result = _run(monkeypatch, scenario, [(10.0, 1200.0)])
    assert result.unservable_tasks == 1 and result.completed == 0


def test_a_scheduled_window_sends_a_low_idle_robot_to_charge_with_no_task_waiting(monkeypatch):
    # No idle drain, so the robot sits at 50 % until the window at 100 s opens; no task ever arrives.
    result = _run(monkeypatch, _scenario(policy="scheduled", idle_w=0.0, windows=(100.0,)), [])
    assert result.charges_started == 1


def test_idle_drain_runs_to_the_end_of_the_shift(monkeypatch):
    # 50 Wh drains at 0.1 Wh/s: empty after 500 s, so 500 of the 1000 s are spent at 0 %.
    result = _run(monkeypatch, _scenario(), [])
    assert result.min_soc == 0.0
    assert result.depleted_robot_s == pytest.approx(500.0)


def test_a_robot_still_queued_at_the_end_counts_its_wait(monkeypatch):
    # Two robots below the critical level go to one charger when a task arrives at 1 s; both reach it at 61 s.
    # The first charges from 61 s past the 200 s horizon, so the second waits 200 - 61 = 139 s.
    scenario = _scenario(robots=2, start_soc=0.02, idle_w=0.0, critical=0.05, horizon_s=200.0)
    result = _run(monkeypatch, scenario, [(1.0, 10.0)])
    assert result.charges_started == 1
    assert result.queue_wait_total_s == pytest.approx(139.0)


def _small_cfg(**overrides):
    cfg = load_decisions(DEFAULT_DECISIONS)
    cfg.update({"workload.replications": 1, "dock.max_chargers": 4})
    cfg.update(overrides)
    return cfg


def test_when_nothing_meets_the_tolerance_the_lowest_loss_row_is_recommended():
    result = plan(_small_cfg(**{"planner.loss_tolerance_pct": -1.0}))  # no loss can be below -1 %
    rec = result["recommendation"]
    lowest = min(result["curves"], key=lambda c: (c["throughput_loss_pct_mean"], c["chargers"]))
    assert rec["met"] is False
    assert (rec["policy"], rec["chargers"]) == (lowest["policy"], lowest["chargers"])
    assert rec["throughput_loss_pct_mean"] == lowest["throughput_loss_pct_mean"]
    assert f"and {rec['chargers']} charger(s)" in build_html(result)


def test_the_scheduled_window_starts_are_recorded_and_shown():
    cfg = _small_cfg()
    result = plan(cfg)
    starts = [float(x) for x in cfg["policy.scheduled_window_starts_s"]]
    assert result["inputs"]["policy.scheduled_window_starts_s"] == starts
    jsonschema.validate(result, json.loads(DEFAULT_SCHEMA.read_text()))
    assert "policy.scheduled_window_starts_s = " + ", ".join(f"{s:g}" for s in starts) in build_html(result)
    assert "flag" not in recorded_inputs({"flag": True, "name": "text", "mixed": [1, "a"]})


def test_the_schema_requires_curves_and_their_loss_range():
    schema = json.loads(DEFAULT_SCHEMA.read_text())
    result = plan(_small_cfg())
    empty = {**result, "curves": []}
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(empty, schema)
    no_range = {**result, "curves": [{k: v for k, v in result["curves"][0].items() if k != "throughput_loss_pct_max"}]}
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(no_range, schema)


def test_a_result_without_a_recommendation_still_renders():
    result = plan(_small_cfg())
    result["recommendation"].update({"met": False, "policy": None, "chargers": None, "throughput_loss_pct_mean": None})
    assert "No recommendation" in build_html(result)
