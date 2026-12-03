"""Tests for tools/factory_quote.py: the POC2 factory inputs give the expected robots, chargers and rupees.

Plain Python, no ROS, no simulator. Run from the repo root:
    python3 -m pytest projects/p10-amr-quote projects/poc2-intralogistics-amr/tests/test_factory_quote.py -q
    (cd projects/p06x-charger-planner && python3 -m pytest -q)
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
import yaml

POC2 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(POC2 / "tools"))

import factory_quote as fq  # noqa: E402


@pytest.fixture(scope="module")
def entries():
    return fq.load_inputs()


@pytest.fixture(scope="module")
def quote(entries):
    return fq.build_quote(entries)


def test_every_input_has_a_unit_and_a_source(entries):
    assert len(entries) >= 30
    for entry in entries.values():
        assert entry.unit and entry.source, entry.key


def test_only_poc2_facts_and_cited_prices_are_marked_sourced(entries):
    # The floor and the speed come from POC2 files; four prices cite quote/sources.md (round 3, job 10).
    assert not entries["floor"].assumed
    assert not entries["robot.speed_m_per_s"].assumed
    cited = ("robot.capex_per_amr_inr", "labour.operator_wage_inr_per_hour", "labour.overhead_factor", "site.shift_hours_per_day")
    for key in cited:
        assert entries[key].source.startswith("quote/sources.md:"), key
    assert entries["dock.charger_capex_inr"].assumed
    assert sum(entry.assumed for entry in entries.values()) == 33


def test_second_hand_sources_say_so(entries):
    # Every cited price line in quote/sources.md is labelled OFFICIAL or SECOND-HAND, or is the overhead sum.
    lines = (fq.POC2 / "quote/sources.md").read_text(encoding="utf-8").splitlines()
    for entry in entries.values():
        if entry.source.startswith("quote/sources.md:"):
            line = lines[int(entry.source.split()[0].split(":")[1]) - 1]
            assert "SECOND-HAND" in line or "OFFICIAL" in line or "parts on lines" in line, entry.key


def test_speed_is_the_measured_average_not_the_nav2_cap(entries):
    # Block 10 (2026-12-03): 0.21 m/s measured on the plant's parts flows (quote/measured-speed-2026-12-03.md);
    # the 0.5 m/s velocity limit in nav2_params.yaml is a cap the robot rarely holds for a whole leg.
    assert entries["robot.speed_m_per_s"].value == 0.21
    assert entries["robot.speed_m_per_s"].source.startswith("quote/measured-speed-2026-12-03.md:")


def test_poc2_plant_needs_three_robots_and_one_charger(quote):
    # Regression numbers from the seeded simulators (p10 seed 1, p06x seeds 0-4), plant v2 floor and the
    # measured 0.21 m/s (2026-12-03). One and two robots leave moves unserved, so the search stops at 3.
    assert quote.robots == 3
    assert [row.robots for row in quote.search_rows] == [1, 2, 3]
    assert all(row.unserved > 0 for row in quote.search_rows[:2])
    assert quote.chargers == 1
    assert quote.chargers_met_tolerance


def test_rupees_match_the_hand_formula(quote):
    moves_per_year = 40 * 8 * 2 * 300  # 192,000
    labour = moves_per_year * 90 / 3600 * 105 * 1.29  # 4,800 h x Rs 105 x 1.29 = Rs 6,50,160
    robot_capex = 3 * 2_500_000  # Rs 75,00,000
    running = robot_capex * 0.08  # Rs 6,00,000
    charger_capex = 1 * 150_000
    net = labour - running  # Rs 50,160
    assert quote.cost.labour_saving_inr_per_year == pytest.approx(650_160)
    assert labour == pytest.approx(650_160)
    assert quote.cost.capex_total_inr == robot_capex
    assert quote.cost.running_cost_inr_per_year == pytest.approx(running)
    assert quote.charger_capex_total_inr == charger_capex
    assert quote.capex_total_inr == robot_capex + charger_capex
    assert quote.payback_months == pytest.approx((robot_capex + charger_capex) / (net / 12))  # about 1830
    assert quote.payback_months == pytest.approx(1830.14, abs=0.01)


def test_busy_time_per_move_is_drive_plus_two_stops(quote):
    # Two 20 s stops plus pick-to-drop and the empty leg back, about 29 m at 0.21 m/s, slowed by 0.92
    # availability: about 3 minutes (192.5 s on 2026-12-03).
    busy, _how = quote.derived["busy seconds per move"]
    assert 40 / 0.92 < busy < 240


def test_saved_page_is_up_to_date(entries, quote):
    page = fq.build_page(entries)  # the quote plus the round 4 business case section
    assert fq.DEFAULT_PAGE.read_text(encoding="utf-8") == page, "run make quote"
    assert "ASSUMED PRICES, NOT A REAL QUOTE" in page
    assert "₹76,50,000" in page


def test_check_mode_passes_on_the_saved_page():
    assert fq.main(["--check"]) == 0


def _write_inputs(tmp_path: Path, mutate) -> Path:
    raw = yaml.safe_load(fq.DEFAULT_INPUTS.read_text(encoding="utf-8"))
    mutate(raw)
    path = tmp_path / "inputs.yaml"
    path.write_text(yaml.safe_dump(raw), encoding="utf-8")
    return path


def test_an_input_with_no_source_is_refused(tmp_path):
    path = _write_inputs(tmp_path, lambda raw: raw["robot"]["speed_m_per_s"].pop("source"))
    with pytest.raises(fq.InputError, match="robot.speed_m_per_s: source is empty"):
        fq.load_inputs(path)


def test_a_source_line_that_does_not_hold_the_value_is_refused(tmp_path):
    def change(raw):
        raw["robot"]["speed_m_per_s"]["value"] = 0.9  # measured-speed-2026-12-03.md:5 says 0.21

    with pytest.raises(fq.InputError, match="does not contain the value 0.9"):
        fq.load_inputs(_write_inputs(tmp_path, change))


def test_a_source_that_is_neither_assumed_nor_a_file_line_is_refused(tmp_path):
    def change(raw):
        raw["labour"]["operator_wage_inr_per_hour"]["source"] = "a friend said so"

    with pytest.raises(fq.InputError, match="must start with 'assumed'"):
        fq.load_inputs(_write_inputs(tmp_path, change))


def test_a_missing_source_file_is_refused(tmp_path):
    def change(raw):
        raw["robot"]["speed_m_per_s"]["source"] = "config/nowhere.yaml:3"

    with pytest.raises(fq.InputError, match="does not exist"):
        fq.load_inputs(_write_inputs(tmp_path, change))


@pytest.mark.parametrize("value, line, ok", [
    (0, "max_vel_x: 0.5", False),     # 0 is not inside 0.5
    (4, "y: -4.0", False),           # 4 is not -4
    (0.5, "max_vel_x: 0.5", True),
    (-4, "y: -4.0", True),
    (2, "count: 2.0", True),
    (2, "gate P2-3 slow zone", False),  # night review: 2 was read out of a gate name
    (1, "Rs 1,290 a day", False),      # night review: 1 was read out of a grouped number
    (105, "Rs 105/h", True),
])
def test_a_value_must_match_a_whole_number_on_its_line(tmp_path, value, line, ok):
    (tmp_path / "src.yaml").write_text(line + "\n", encoding="utf-8")
    entry = fq.Entry("x.y", value, "m", "src.yaml:1")
    if ok:
        fq.check_source(entry, base=tmp_path)
    else:
        with pytest.raises(fq.InputError):
            fq.check_source(entry, base=tmp_path)


def test_a_floor_with_no_work_stations_is_refused():
    # Night review 2026-11-29: an empty station list used to crash with ZeroDivisionError (not caught by main).
    class Graph:
        def nodes_of(self, kind):
            return ["charger"] if kind == fq.t.NodeKind.CHARGER else []

    with pytest.raises(fq.InputError, match="at least one pick station or dock"):
        fq.mean_trip_to_charger_s(Graph(), 0.5)


@pytest.mark.parametrize("shifts", [1, 2, 3])
def test_the_charger_simulation_covers_every_shift_back_to_back(entries, shifts):
    """CodeRabbit, 2026-11-29: the horizon was one shift whatever the roster, so a 3-shift floor's robots
    started near full and were never drained by shifts 2 and 3; chargers came out too few."""
    changed = dict(entries)
    changed["site.shifts_per_day"] = fq.Entry("site.shifts_per_day", shifts, "shifts per day", "test")
    cfg = fq.p06x_config(changed, robots=2, busy_s_per_task=60.0, trip_s=30.0)
    shift_s = float(entries["site.shift_hours_per_day"].value) * 3600.0
    assert cfg["workload.horizon_s"] == shift_s * shifts
    breaks = [float(s) for s in entries["policy.scheduled_window_starts_s"].value]
    assert cfg["policy.scheduled_window_starts_s"] == [b + k * shift_s for k in range(shifts) for b in breaks]
    assert max(cfg["policy.scheduled_window_starts_s"]) < cfg["workload.horizon_s"]
