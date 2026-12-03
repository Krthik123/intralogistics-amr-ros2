"""Tests for tools/business_case.py: the round 4 scenarios, pinned through the quote tool.

Every expected number here is worked by hand from the quote's own formulas and must match what the tool
computes; none is copied from the page. Plain Python, no ROS. Run from the repo root:
    python3 -m pytest projects/poc2-intralogistics-amr/tests/test_business_case.py -q
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
import yaml

POC2 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(POC2 / "tools"))

import business_case as bc  # noqa: E402
import factory_quote as fq  # noqa: E402

ROBOTS = 3  # plant v2 floor at the measured 0.21 m/s (2026-12-03); was 2 at the 0.5 m/s cap
CAPEX = ROBOTS * 2_500_000 + 150_000  # 3 robots + 1 charger at list price
SERVICE = 0.08 * ROBOTS * 2_500_000  # robot service per year at list price
MIN_COST = 105 * 1.29  # legal minimum, employer cost per worked hour (Rs 135.45)
UPPER_COST = 159.4 * 1.16  # ASI emoluments per person engaged (Rs 184.90)


def hours(shifts: int, days: int) -> float:
    """Human work hours saved a year: 40 moves an hour x 8 h x shifts x days x 90 s."""
    return 40 * 8 * shifts * days * 90 / 3600


def payback(cost_per_hour: float, shifts: int, days: int, price: float = 1.0) -> float:
    capex = ROBOTS * 2_500_000 * price + 150_000
    net = hours(shifts, days) * cost_per_hour - SERVICE * price
    return capex / (net / 12)


@pytest.fixture(scope="module")
def entries():
    return fq.load_inputs()


@pytest.fixture(scope="module")
def scen():
    return bc.load_scenarios()


@pytest.fixture(scope="module")
def case(entries, scen):
    return bc.build(entries, scen)


# ---- inputs ----------------------------------------------------------------------------------------------

def test_every_scenario_value_is_sourced_or_assumed(scen):
    entries = [scen.target_payback_months, scen.shifts, scen.price_factors, *scen.days.values()]
    for wage in scen.wages.values():
        entries += [wage.wage, wage.overhead]
    for entry in entries:
        assert entry.unit and entry.source
        assert entry.assumed or ":" in entry.source.split()[0], entry.key


def test_asi_wages_cite_official_lines(scen):
    lines = (POC2 / "quote" / "sources.md").read_text(encoding="utf-8").splitlines()
    for key in ("asi_average_worker", "asi_emoluments_per_person"):
        wage = scen.wages[key]
        assert not wage.wage.assumed and not wage.overhead.assumed
        line_no = int(wage.wage.source.split()[0].split(":")[1])
        assert lines[line_no - 1].startswith("asi_")
    assert "OFFICIAL (MoSPI)" in lines[29] and "228037" in lines[29]  # sources.md line 30
    assert "OFFICIAL (MoSPI)" in lines[30] and "382451" in lines[30]  # sources.md line 31
    assert 228037 / (300 * 8) == pytest.approx(95.0, abs=0.05)
    assert 382451 / (300 * 8) == pytest.approx(159.4, abs=0.05)


def test_the_above_minimum_wage_is_above_the_minimum(scen):
    upper = scen.wages["asi_emoluments_per_person"].cost_per_hour
    minimum = scen.wages["legal_minimum"].cost_per_hour
    assert upper == pytest.approx(UPPER_COST) and upper > minimum
    # The official average worker costs LESS per worked hour than the Area A minimum: a finding, kept visible.
    assert scen.wages["asi_average_worker"].cost_per_hour < minimum


def test_a_bad_scenario_source_is_refused(tmp_path):
    raw = yaml.safe_load(bc.DEFAULT_SCENARIOS.read_text(encoding="utf-8"))
    raw["wages"]["asi_average_worker"]["wage_inr_per_hour"]["source"] = "quote/sources.md:33 but wrong"
    raw["wages"]["asi_average_worker"]["wage_inr_per_hour"]["value"] = 120.0
    path = tmp_path / "scenarios.yaml"
    path.write_text(yaml.safe_dump(raw), encoding="utf-8")
    with pytest.raises(fq.InputError, match="does not contain the value"):
        bc.load_scenarios(path)


# ---- overrides change only what they name -----------------------------------------------------------------

def test_a_scenario_changes_only_its_named_inputs(entries, scen):
    changes = bc.overrides(scen, 3, "seven_day", "asi_emoluments_per_person", 0.6, entries)
    changed = bc.apply(entries, changes)
    differ = {key for key in entries if changed[key].value != entries[key].value}
    assert differ == set(changes)
    assert changed["robot.capex_per_amr_inr"].value == pytest.approx(1_500_000)
    assert all(changed[key].source.startswith("scenario override of:") for key in changes)
    assert entries["site.shifts_per_day"].value == 2  # the inputs themselves are untouched


def test_an_unknown_override_is_refused(entries):
    with pytest.raises(fq.InputError, match="not a quote input"):
        bc.apply(entries, {"site.no_such_input": 1})


# ---- pinned scenario numbers -------------------------------------------------------------------------------

def test_base_scenario_is_the_plain_quote(entries, case):
    base = case.get()
    quote = fq.build_quote(entries)
    assert base.payback_months == pytest.approx(quote.payback_months)
    assert base.payback_months == pytest.approx(payback(MIN_COST, 2, 300))  # 1830.1


def test_robot_and_charger_counts_never_change(case):
    # Shifts, days, wage and price do not change the hourly load, so p10 gives the same fleet everywhere.
    # Chargers: one shift needs 2 (p06x loses more than 2 % of moves with one charger over the shorter
    # horizon), two or three shifts need 1. Regression numbers, 2026-12-03.
    assert {r.robots for r in case.grid.values()} == {ROBOTS}
    assert {key: r.chargers for key, r in case.grid.items() if r.chargers != 1} == {
        key: 2 for key in case.grid if key[0] == 1}
    assert len(case.grid) == 3 * 2 * 3 * 3


@pytest.mark.parametrize("change, shifts, days, cost, price, expected", [
    ({"shifts": 3}, 3, 300, MIN_COST, 1.0, 244.6),
    ({"days": "seven_day"}, 2, 350, MIN_COST, 1.0, 579.1),
    ({"wage": "asi_average_worker", "shifts": 3}, 3, 300, 95.0 * 1.16, 1.0, 474.6),
    ({"wage": "asi_emoluments_per_person"}, 2, 300, UPPER_COST, 1.0, 319.3),
    ({"price": 0.8}, 2, 300, MIN_COST, 0.8, 433.7),
    ({"price": 0.6}, 2, 300, MIN_COST, 0.6, 192.3),
    ({"shifts": 3, "days": "seven_day", "wage": "asi_emoluments_per_person", "price": 0.6}, 3, 350, UPPER_COST, 0.6, 46.8),
    ({"shifts": 3, "wage": "asi_emoluments_per_person", "price": 0.6}, 3, 300, UPPER_COST, 0.6, 57.4),
])
def test_scenario_payback_matches_the_hand_formula(case, change, shifts, days, cost, price, expected):
    result = case.get(**{**bc.BASE, **change})
    assert result.payback_months == pytest.approx(payback(cost, shifts, days, price))
    assert result.payback_months == pytest.approx(expected, abs=0.05)


def test_one_shift_never_pays_back_at_the_minimum(case):
    result = case.get(shifts=1)
    assert result.net_inr == pytest.approx(hours(1, 300) * MIN_COST - SERVICE)  # -2,74,920
    assert result.net_inr < 0 and result.payback_months is None


# ---- break-even points, checked by running the tool at them ------------------------------------------------

def test_break_even_cost_formulas(case):
    base = case.get()
    assert base.hours_saved == pytest.approx(hours(2, 300))  # 4,800
    assert base.break_even_cost_per_hour() == pytest.approx(SERVICE / 4800)  # Rs 125
    assert base.break_even_cost_per_hour(36) == pytest.approx((SERVICE + 12 * CAPEX / 36) / 4800)  # Rs 656.25


@pytest.mark.parametrize("target, check", [(None, "net"), (36, "payback")])
def test_tool_agrees_at_the_break_even_wage(entries, case, target, check):
    base = case.get()
    wage = base.break_even_cost_per_hour(target) / 1.29  # base wage that gives that employer cost
    quote = fq.build_quote(bc.apply(entries, {"labour.operator_wage_inr_per_hour": wage}))
    if check == "net":
        assert quote.cost.net_saving_inr_per_year == pytest.approx(0, abs=1e-6)
    else:
        assert quote.payback_months == pytest.approx(36)


def test_fewest_shifts_to_reach_the_target(case):
    # With 3 robots no wage, roster or price in the grid pays back within 36 months; the best cell is
    # 3 shifts, 7 days, ASI upper wage, price -40 %: 46.8 months.
    for wage in ("legal_minimum", "asi_average_worker", "asi_emoluments_per_person"):
        for days in ("six_day", "seven_day"):
            for price in (1.0, 0.8, 0.6):
                assert case.fewest_shifts(days, wage, price) is None


# ---- the page -----------------------------------------------------------------------------------------------

def test_page_carries_the_section_and_is_up_to_date(entries):
    page = fq.build_page(entries)
    assert fq.DEFAULT_PAGE.read_text(encoding="utf-8") == page, "run make quote"
    assert "## When an AMR pays off in an Indian factory" in page
    assert page.index("## When an AMR pays off") < page.index("## Robots: fleet sizes tried")
    assert "| 3, 7 days | 171 | 112 | 72 |" in page  # no cell is within 36 months, so none is bold


def test_no_scenarios_file_means_no_section(entries, tmp_path):
    assert bc.section(entries, tmp_path / "missing.yaml") == ""
    page = fq.build_page(entries, tmp_path / "missing.yaml")
    assert "When an AMR pays off" not in page
    assert page == fq.render_page(fq.build_quote(entries), entries)


def test_edited_quote_inputs_are_refused_rather_than_compared_against_a_stale_base(entries):
    edited = bc.apply(entries, {"site.shifts_per_day": 3})
    with pytest.raises(fq.InputError, match="differs from the quote inputs"):
        bc.section(edited)


def test_verdict_follows_the_target(entries, tmp_path):
    raw = yaml.safe_load(bc.DEFAULT_SCENARIOS.read_text(encoding="utf-8"))
    raw["target_payback_months"]["value"] = 2000  # base payback is 1830 months
    del raw["working_days"]["seven_day"]  # a file without the 7-day option still builds
    path = tmp_path / "scenarios.yaml"
    path.write_text(yaml.safe_dump(raw), encoding="utf-8")
    text = bc.section(entries, path)
    assert "pays off within the 2000-month target" in text
    assert "7 days a week" not in text
    assert "does not pay off within the 36-month target" in bc.section(entries)


# ---- night review 2026-11-29: loud failures instead of silent or cryptic ones -----------------------------

def test_a_named_scenarios_file_that_does_not_exist_is_an_error(tmp_path, capsys):
    # Only the default file may be missing; a typo in --scenarios used to drop the section silently.
    out = tmp_path / "page.md"
    assert fq.main(["--scenarios", str(tmp_path / "typo.yaml"), "--out", str(out)]) == 1
    assert "does not exist" in capsys.readouterr().err
    assert not out.exists()


@pytest.mark.parametrize("field, keep", [("shifts_per_day", [1, 3]), ("robot_price_factors", [0.8, 0.6])])
def test_scenarios_without_the_base_row_are_refused(tmp_path, field, keep):
    raw = yaml.safe_load(bc.DEFAULT_SCENARIOS.read_text(encoding="utf-8"))
    raw[field]["value"] = keep
    raw[field]["source"] = "assumed (test)"
    path = tmp_path / "scenarios.yaml"
    path.write_text(yaml.safe_dump(raw), encoding="utf-8")
    with pytest.raises(fq.InputError, match="must keep the base"):
        bc.load_scenarios(path)
