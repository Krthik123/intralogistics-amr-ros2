"""Tests for the shared contracts: decisions file, report schema, and the types module.

Run from the repo root:
    python3 -m pytest projects/p10-amr-quote/tests/test_contracts.py -q
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
CONTRACTS = HERE.parent / "contracts"
sys.path.insert(0, str(CONTRACTS))

import p10_types as t  # noqa: E402
from jsonschema import Draft202012Validator  # noqa: E402

DECISIONS = CONTRACTS / "decisions.yaml"
SCHEMA = CONTRACTS / "report.schema.json"


def _example_report() -> dict:
    site = t.SiteProfile(orders_per_hour=120, shift_hours_per_day=8, shifts_per_day=2, working_days_per_year=300)
    cost = t.CostResult(
        robots=3,
        capex_total_inr=3_000_000.0,
        labour_saving_inr_per_year=1_000_000.0,
        running_cost_inr_per_year=240_000.0,
        net_saving_inr_per_year=760_000.0,
        payback_months=47.4,
    )
    report = t.Report(
        schema_version="1",
        site_name="Example site",
        site=site,
        search=[t.SearchRow(robots=2, throughput_per_hour=80.0, utilisation_mean=0.99, unserved=30, meets_target=False),
                t.SearchRow(robots=3, throughput_per_hour=118.0, utilisation_mean=0.74, unserved=0, meets_target=True)],
        recommended_robots=3,
        cost=cost,
        assumptions=["Example numbers for the contract test only."],
        not_real=["Example report, not a quote."],
    )
    return report.to_dict()


def test_decisions_file_loads_with_nulls_allowed():
    d = t.load_decisions(DECISIONS)
    assert d.currency == "INR"
    assert d.robot.capex_per_amr_inr is None  # rupee values are never filled by a guess
    assert set(d.missing_for_quote()) == {"robot.capex_per_amr_inr", "labour.operator_wage_inr_per_hour"}


def test_every_decision_line_has_a_unit_comment():
    # Each value line in decisions.yaml must carry a comment that says its unit or meaning.
    value_line = re.compile(r"^\s+[a-z_]+: .+")
    bad = []
    for line in DECISIONS.read_text(encoding="utf-8").splitlines():
        if value_line.match(line) and "#" not in line:
            bad.append(line)
    assert bad == [], f"value lines without a comment: {bad}"


def test_decisions_rejects_bad_fraction(tmp_path):
    text = DECISIONS.read_text(encoding="utf-8").replace("availability: 0.92", "availability: 1.5")
    path = tmp_path / "bad.yaml"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(t.DecisionsError, match="robot.availability"):
        t.load_decisions(path)


@pytest.mark.parametrize(
    ("old", "new", "named"),
    [
        ("capex_per_amr_inr: 2500000", "capex_per_amr_inr: .nan", "robot.capex_per_amr_inr"),
        ("capex_per_amr_inr: 2500000", "capex_per_amr_inr: .inf", "robot.capex_per_amr_inr"),
        ("peak_factor: 1.5", "peak_factor: 0.5", "sim.peak_factor"),
        ("warmup_hours: 0.5", "warmup_hours: -1", "sim.warmup_hours"),
    ],
)
def test_decisions_rejects_values_outside_their_range(tmp_path, old, new, named):
    # CodeRabbit (POC2 Q12): NaN rupees passed (NaN < 0 is false) and counted as supplied; peak 0.5 and
    # warm-up -1 passed although decisions.yaml says 1 or more and hours not counted.
    demo = HERE.parent / "examples" / "decisions.demo.yaml"
    text = demo.read_text(encoding="utf-8")
    assert old in text
    path = tmp_path / "bad.yaml"
    path.write_text(text.replace(old, new), encoding="utf-8")
    with pytest.raises(t.DecisionsError, match=named.replace(".", r"\.")):
        t.load_decisions(path)


def test_decisions_keep_the_boundary_values(tmp_path):
    demo = HERE.parent / "examples" / "decisions.demo.yaml"
    text = demo.read_text(encoding="utf-8").replace("peak_factor: 1.5", "peak_factor: 1").replace("warmup_hours: 0.5", "warmup_hours: 0")
    text = text.replace("capex_per_amr_inr: 2500000", "capex_per_amr_inr: 0")
    path = tmp_path / "edge.yaml"
    path.write_text(text, encoding="utf-8")
    d = t.load_decisions(path)
    assert (d.sim.peak_factor, d.sim.warmup_hours, d.robot.capex_per_amr_inr) == (1.0, 0.0, 0.0)


def test_cost_and_fleet_sim_import_on_their_own():
    # CodeRabbit (POC2 Q12): with only src on the path, `import p10.cost` failed (no p10_types) unless
    # p10.quote or p10.floor had been imported first.
    import subprocess

    src = str(HERE.parent / "src")
    for name in ("p10.cost", "p10.fleet_sim"):
        code = f"import sys; sys.path.insert(0, {src!r}); import {name}"
        done = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True)
        assert done.returncode == 0, (name, done.stderr)


def test_decisions_rejects_missing_key(tmp_path):
    text = DECISIONS.read_text(encoding="utf-8").replace("  max_robots: 40", "")
    path = tmp_path / "missing.yaml"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(t.DecisionsError, match="max_robots"):
        t.load_decisions(path)


def test_demo_decisions_fill_every_rupee_value():
    demo = HERE.parent / "examples" / "decisions.demo.yaml"
    d = t.load_decisions(demo)
    assert d.missing_for_quote() == []


def test_report_schema_accepts_example_report():
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema).validate(_example_report())


def test_report_schema_refuses_extra_field():
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    bad = _example_report()
    bad["invented_price_inr"] = 1
    errors = list(Draft202012Validator(schema).iter_errors(bad))
    assert errors, "an unknown field must be refused"


def test_report_with_no_fleet_meeting_target_has_null_cost():
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    report = _example_report()
    report["recommended_robots"] = None
    report["cost"] = None
    Draft202012Validator(schema).validate(report)


def test_floor_graph_lookup():
    g = t.FloorGraph(
        name="tiny",
        width_m=10,
        height_m=5,
        nodes=[t.Node("P1", t.NodeKind.PICK, 1, 1), t.Node("D1", t.NodeKind.DOCK, 9, 1)],
        edges=[t.Edge("P1", "D1", 8.0)],
    )
    assert g.node("D1").kind == t.NodeKind.DOCK
    assert [n.id for n in g.nodes_of(t.NodeKind.PICK)] == ["P1"]
    with pytest.raises(KeyError):
        g.node("nope")


def test_unserved_is_released_minus_done():
    r = t.SimResult(robots=2, sim_hours=8, tasks_released=100, tasks_done=97,
                    throughput_per_hour=12.1, utilisation_mean=0.5, mean_task_s=200.0)
    assert r.unserved == 3
