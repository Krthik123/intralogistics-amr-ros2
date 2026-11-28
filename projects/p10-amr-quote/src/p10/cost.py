"""Rupee figures for a fleet: capex, labour saved, running cost, net saving and payback.

Every rupee value comes from decisions.yaml, never from this file. A quote refuses to run
while a rupee value it needs is still null (SPEC.md section 7). The arithmetic is simple and
says so: no interest, depreciation, tax, price change or ramp-up (see PC_CHECKS and
overview.md "not real yet").

Units: money in INR (rupees) per year unless the name says otherwise. Time in seconds for a
human move, converted to hours before multiplying by the hourly wage.
"""

from __future__ import annotations

import sys
from pathlib import Path

_CONTRACTS = Path(__file__).resolve().parents[2] / "contracts"
if str(_CONTRACTS) not in sys.path:  # same as floor.py: works without another module importing first
    sys.path.insert(0, str(_CONTRACTS))

from p10_types import CostResult, Decisions, SiteProfile  # noqa: E402

_SECONDS_PER_HOUR = 3600.0


def _require_rupee_inputs(decisions: Decisions) -> None:
    """Refuse when a rupee value is null, naming the first missing key."""
    missing = decisions.missing_for_quote()
    if missing:
        raise ValueError(f"{missing[0]} is empty in decisions.yaml; a quote needs it. Refused.")


def tasks_per_year(site: SiteProfile) -> float:
    """Tote moves per year: orders per hour times operating hours per day times working days.

    shift_hours_per_day is the length of one shift, so shifts_per_day times it gives the
    operating hours in a day (two 8-hour shifts is 16 operating hours).
    """
    operating_hours_per_day = site.shift_hours_per_day * site.shifts_per_day
    return site.orders_per_hour * operating_hours_per_day * site.working_days_per_year


def cost_for(robots: int, site: SiteProfile, decisions: Decisions) -> CostResult:
    """Compute the rupee figures for a given robot count. Refuses while a rupee value is null."""
    _require_rupee_inputs(decisions)
    if robots < 0:
        raise ValueError("robots cannot be negative")

    capex_per_amr = decisions.robot.capex_per_amr_inr
    wage = decisions.labour.operator_wage_inr_per_hour
    assert capex_per_amr is not None and wage is not None  # guaranteed by the check above

    capex_total = robots * capex_per_amr
    hours_saved_per_year = tasks_per_year(site) * decisions.labour.human_seconds_per_task / _SECONDS_PER_HOUR
    labour_saving = hours_saved_per_year * wage * decisions.labour.overhead_factor
    running_cost = robots * capex_per_amr * decisions.running.service_pct_of_capex_per_year
    net_saving = labour_saving - running_cost

    payback: float | None
    if net_saving > 0:
        payback = capex_total / (net_saving / 12.0)
    else:
        payback = None  # zero or negative net saving: the robots never pay back

    return CostResult(
        robots=robots,
        capex_total_inr=capex_total,
        labour_saving_inr_per_year=labour_saving,
        running_cost_inr_per_year=running_cost,
        net_saving_inr_per_year=net_saving,
        payback_months=payback,
    )


def quote_numbers(robots: int, site: SiteProfile, decisions: Decisions) -> CostResult:
    """The public entry for a quote: the same arithmetic as cost_for, after the null check.

    Raises ValueError naming the first empty rupee key in decisions.yaml.
    """
    _require_rupee_inputs(decisions)
    return cost_for(robots, site, decisions)
