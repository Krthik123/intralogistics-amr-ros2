"""Tests for the quote module: report building, the rupee format, the report file and the HTML page.

Uses hand-built search rows and cost results only. It does not need the floor loader or simulator.
Run from the repo root:
    python3 -m pytest projects/p10-amr-quote/tests/test_quote.py -q
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent
sys.path.insert(0, str(PROJECT / "src"))
sys.path.insert(0, str(PROJECT / "contracts"))

import p10_types as t  # noqa: E402
from p10 import quote as q  # noqa: E402

SCHEMA = PROJECT / "contracts" / "report.schema.json"
DEMO = PROJECT / "examples" / "decisions.demo.yaml"
REAL = PROJECT / "contracts" / "decisions.yaml"


def _site() -> t.SiteProfile:
    return t.SiteProfile(orders_per_hour=120, shift_hours_per_day=8, shifts_per_day=2, working_days_per_year=300)


def _rows() -> list[t.SearchRow]:
    return [
        t.SearchRow(robots=1, throughput_per_hour=40.0, utilisation_mean=0.99, unserved=80, meets_target=False),
        t.SearchRow(robots=2, throughput_per_hour=80.0, utilisation_mean=0.99, unserved=30, meets_target=False),
        t.SearchRow(robots=3, throughput_per_hour=118.0, utilisation_mean=0.74, unserved=0, meets_target=True),
    ]


def _cost(robots: int = 3) -> t.CostResult:
    return t.CostResult(
        robots=robots,
        capex_total_inr=7_500_000.0,
        labour_saving_inr_per_year=2_000_000.0,
        running_cost_inr_per_year=600_000.0,
        net_saving_inr_per_year=1_400_000.0,
        payback_months=64.3,
    )


def _build(decisions_path: Path = DEMO, rows=None, cost="default", **kw) -> t.Report:
    decisions = t.load_decisions(decisions_path)
    rows = _rows() if rows is None else rows
    if cost == "default":
        cost = _cost() if any(r.meets_target for r in rows) else None
    return q.build_report("Example site", _site(), rows, cost, decisions, **kw)


def test_inr_uses_indian_grouping_and_the_rupee_sign():
    assert q.inr(150000) == "₹1,50,000"
    assert q.inr(2500000) == "₹25,00,000"
    assert q.inr(12345678) == "₹1,23,45,678"
    assert q.inr(1234) == "₹1,234"
    assert q.inr(999) == "₹999"
    assert q.inr(0) == "₹0"


def test_recommended_is_the_smallest_fleet_that_meets_target():
    report = _build()
    assert report.recommended_robots == 3
    assert report.cost is not None and report.cost.robots == 3


def test_no_fleet_meeting_target_gives_null_recommendation_and_cost():
    rows = [t.SearchRow(robots=1, throughput_per_hour=40.0, utilisation_mean=0.99, unserved=80, meets_target=False)]
    report = _build(rows=rows, cost=None)
    assert report.recommended_robots is None
    assert report.cost is None


def test_build_refuses_when_a_rupee_value_is_empty():
    decisions = t.load_decisions(REAL)
    with pytest.raises(ValueError, match="robot.capex_per_amr_inr"):
        q.build_report("Example site", _site(), _rows(), _cost(), decisions)


def test_build_refuses_a_cost_that_does_not_match_the_search():
    with pytest.raises(ValueError, match="recommended fleet is 3"):
        _build(cost=_cost(robots=2))


def test_build_refuses_a_cost_when_no_fleet_meets_target():
    rows = [t.SearchRow(robots=1, throughput_per_hour=40.0, utilisation_mean=0.99, unserved=80, meets_target=False)]
    with pytest.raises(ValueError, match="no fleet size meets the target"):
        _build(rows=rows, cost=_cost(robots=1))


def test_build_refuses_a_fleet_that_meets_target_without_cost():
    with pytest.raises(ValueError, match="cost result is required"):
        _build(cost=None)


def test_not_real_list_is_the_spec_list():
    report = _build()
    assert report.not_real == q.NOT_REAL
    assert len(report.not_real) >= 9
    assert any("No PDF" in line for line in report.not_real)


def test_assumptions_name_every_non_sourced_value():
    text = " | ".join(_build().assumptions)
    for needle in ("Robot speed", "Load and unload", "availability", "Overhead factor",
                   "per tote move", "Service and spares", "Random seed", "utilisation"):
        assert needle in text, needle


def test_assumptions_say_example_for_the_demo_file():
    report = _build(example_inputs=True)
    assert any("EXAMPLE INPUTS" in line.upper() for line in report.assumptions)


def test_write_report_writes_both_files_and_json_validates(tmp_path):
    report = _build()
    paths = q.write_report(report, tmp_path, example_inputs=True)
    assert [p.name for p in paths] == ["report.json", "quote.html"]
    assert all(p.exists() for p in paths)

    data = json.loads((tmp_path / "report.json").read_text(encoding="utf-8"))
    assert set(data) == set(report.to_dict())
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    Draft202012Validator(schema).validate(data)


def test_report_with_null_cost_still_validates(tmp_path):
    rows = [t.SearchRow(robots=1, throughput_per_hour=40.0, utilisation_mean=0.99, unserved=80, meets_target=False)]
    report = _build(rows=rows, cost=None)
    q.write_report(report, tmp_path)
    data = json.loads((tmp_path / "report.json").read_text(encoding="utf-8"))
    Draft202012Validator(json.loads(SCHEMA.read_text(encoding="utf-8"))).validate(data)
    assert data["recommended_robots"] is None and data["cost"] is None


def test_same_inputs_give_byte_identical_report(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    q.write_report(_build(), a, example_inputs=True)
    q.write_report(_build(), b, example_inputs=True)
    assert (a / "report.json").read_bytes() == (b / "report.json").read_bytes()
    assert (a / "quote.html").read_bytes() == (b / "quote.html").read_bytes()


def test_html_shows_example_banner_and_rupee_sign(tmp_path):
    q.write_report(_build(), tmp_path, example_inputs=True)
    page = (tmp_path / "quote.html").read_text(encoding="utf-8")
    assert "EXAMPLE INPUTS, NOT A QUOTE" in page
    assert "₹" in page
    assert "₹75,00,000" in page  # capex 7,500,000 rupees, grouped the Indian way
    assert "₹20,00,000" in page  # labour saving 2,000,000 rupees per year


def test_html_has_no_banner_for_real_inputs_and_no_external_scripts(tmp_path):
    q.write_report(_build(), tmp_path, example_inputs=False)
    page = (tmp_path / "quote.html").read_text(encoding="utf-8")
    assert "EXAMPLE INPUTS" not in page
    assert "<script" not in page.lower()
    assert "http://" not in page and "https://" not in page
    assert 'charset="utf-8"' in page


def test_html_escapes_the_site_name(tmp_path):
    report = q.build_report("<b>Bad</b> & site", _site(), _rows(), _cost(), t.load_decisions(DEMO))
    q.write_report(report, tmp_path)
    page = (tmp_path / "quote.html").read_text(encoding="utf-8")
    assert "<b>Bad</b>" not in page
    assert "&lt;b&gt;Bad&lt;/b&gt; &amp; site" in page


def test_html_no_quote_page_when_target_is_missed(tmp_path):
    rows = [t.SearchRow(robots=1, throughput_per_hour=40.0, utilisation_mean=0.99, unserved=80, meets_target=False)]
    report = _build(rows=rows, cost=None)
    q.write_report(report, tmp_path)
    page = (tmp_path / "quote.html").read_text(encoding="utf-8")
    assert "No fleet size up to the search limit meets the target" in page
    assert "₹" not in page.split("<h2>Assumptions</h2>")[0]
