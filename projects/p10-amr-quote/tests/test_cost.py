"""Tests for the cost model: rupee arithmetic, payback rule, and the null refusal.

Run from the repo root:
    python3 -m pytest projects/p10-amr-quote/tests/test_cost.py -q
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "contracts"))

from p10 import cost  # noqa: E402
from p10_types import (  # noqa: E402
    Decisions,
    LabourDecisions,
    RobotDecisions,
    RunningDecisions,
    SimDecisions,
    SiteProfile,
)

SITE = SiteProfile(orders_per_hour=120, shift_hours_per_day=8, shifts_per_day=2, working_days_per_year=300)


def make_decisions(
    capex: float | None = 1_000_000.0,
    wage: float | None = 200.0,
    service_pct: float = 0.1,
    human_seconds: float = 90.0,
    overhead: float = 1.0,
) -> Decisions:
    return Decisions(
        currency="INR",
        robot=RobotDecisions(speed_m_per_s=1.2, load_unload_s=20.0, availability=0.92, capex_per_amr_inr=capex),
        labour=LabourDecisions(
            operator_wage_inr_per_hour=wage,
            overhead_factor=overhead,
            human_seconds_per_task=human_seconds,
        ),
        running=RunningDecisions(service_pct_of_capex_per_year=service_pct),
        sim=SimDecisions(
            sim_hours=8.0,
            warmup_hours=0.5,
            peak_factor=1.5,
            random_seed=1,
            max_robots=40,
            utilisation_target=0.8,
        ),
    )


def test_tasks_per_year_follows_the_spec_formula() -> None:
    # 120 orders/h x (8 h x 2 shifts) x 300 days
    assert cost.tasks_per_year(SITE) == 120 * 16 * 300


def test_cost_arithmetic_with_hand_values() -> None:
    decisions = make_decisions(capex=1_000_000.0, wage=200.0, service_pct=0.1, human_seconds=90.0, overhead=1.0)
    result = cost.quote_numbers(2, SITE, decisions)
    tasks = 120 * 16 * 300  # 576,000 tote moves a year
    expected_labour = tasks * 90.0 / 3600.0 * 200.0 * 1.0  # 8,000 h x Rs 200 = Rs 16,00,000
    expected_running = 2 * 1_000_000.0 * 0.1  # Rs 2,00,000
    assert result.capex_total_inr == 2_000_000.0
    assert result.labour_saving_inr_per_year == pytest.approx(expected_labour)
    assert result.running_cost_inr_per_year == pytest.approx(expected_running)
    assert result.net_saving_inr_per_year == pytest.approx(expected_labour - expected_running)
    assert result.payback_months == pytest.approx(2_000_000.0 / ((expected_labour - expected_running) / 12.0))


def test_payback_is_none_when_net_saving_is_zero() -> None:
    # No wage and no service cost: labour saving 0 and running cost 0, so net saving is exactly 0.
    decisions = make_decisions(wage=0.0, service_pct=0.0)
    result = cost.quote_numbers(3, SITE, decisions)
    assert result.net_saving_inr_per_year == 0.0
    assert result.payback_months is None


def test_payback_is_none_when_net_saving_is_negative() -> None:
    decisions = make_decisions(wage=1.0, service_pct=0.5)
    result = cost.quote_numbers(1, SITE, decisions)
    assert result.net_saving_inr_per_year < 0
    assert result.payback_months is None


def test_quote_refuses_when_capex_is_null() -> None:
    decisions = make_decisions(capex=None)
    with pytest.raises(ValueError, match="robot.capex_per_amr_inr"):
        cost.quote_numbers(2, SITE, decisions)


def test_quote_refuses_when_wage_is_null() -> None:
    decisions = make_decisions(wage=None)
    with pytest.raises(ValueError, match="labour.operator_wage_inr_per_hour"):
        cost.quote_numbers(2, SITE, decisions)


def test_cost_for_also_refuses_null_rupees() -> None:
    with pytest.raises(ValueError, match="robot.capex_per_amr_inr"):
        cost.cost_for(2, SITE, make_decisions(capex=None))
