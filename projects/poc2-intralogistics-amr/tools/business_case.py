#!/usr/bin/env python3
"""POC2 business case: is the factory AMR worth it in India? What-if scenarios run through the quote tool.

Each scenario copies the quote inputs (quote/factory_inputs.yaml), changes only the inputs named in
quote/scenarios.yaml (shifts per day, working days, wage with its overhead, robot price), and runs the
SAME tools/factory_quote.py:build_quote on them: p10 picks the robots, p06x the chargers, p10's cost
model the rupees. Nothing is changed silently: the page lists every override and its source.

It also works out two break-even points from the formulas the quote already uses:
  labour saving per year = hours of human work saved x wage x overhead
  net saving             = labour saving - robot service cost
  payback months         = total capex / (net saving / 12)
so the employer cost per worked hour (wage x overhead) at which
  net saving = 0              is  service cost / hours saved               (below it, never pays back)
  payback = target months     is  (service cost + 12 x capex / target) / hours saved

Run (plain Python 3.12, PyYAML only); the quote page includes this section through `make quote`:
    python3 projects/poc2-intralogistics-amr/tools/business_case.py     # print the section
"""

from __future__ import annotations

import dataclasses
import sys
from dataclasses import dataclass
from itertools import product
from pathlib import Path
from typing import Any

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))

import factory_quote as fq  # noqa: E402
from p10.quote import inr  # noqa: E402  (imported by factory_quote's path set-up)

DEFAULT_SCENARIOS = fq.POC2 / "quote" / "scenarios.yaml"
BASE = {"shifts": 2, "days": "six_day", "wage": "legal_minimum", "price": 1.0}  # = factory_inputs.yaml


@dataclass(frozen=True)
class WageOption:
    key: str
    label: str
    short: str  # column header
    wage: fq.Entry
    overhead: fq.Entry

    @property
    def cost_per_hour(self) -> float:
        """Employer cost of one worked hour: wage x overhead."""
        return float(self.wage.value) * float(self.overhead.value)


@dataclass(frozen=True)
class Scenarios:
    target_payback_months: fq.Entry
    shifts: fq.Entry  # value: list of shifts per day
    days: dict[str, fq.Entry]  # "six_day" / "seven_day" -> working days per year
    wages: dict[str, WageOption]
    price_factors: fq.Entry  # value: list of shares of the list price


@dataclass(frozen=True)
class Result:
    """One scenario's answer, all from build_quote on the overridden inputs."""

    shifts: int
    days_key: str
    wage_key: str
    price: float
    robots: int
    chargers: int
    capex_total_inr: float  # robots plus chargers
    labour_saving_inr: float
    running_inr: float
    net_inr: float
    payback_months: float | None
    hours_saved: float  # human work hours saved per year
    cost_per_hour: float  # wage x overhead used

    def break_even_cost_per_hour(self, target_months: float | None = None) -> float:
        """Employer cost per worked hour for net = 0 (no target) or for payback = target months."""
        needed_net = 0.0 if target_months is None else 12.0 * self.capex_total_inr / target_months
        return (self.running_inr + needed_net) / self.hours_saved


def _entry(key: str, item: Any) -> fq.Entry:
    if not isinstance(item, dict):
        raise fq.InputError(f"{key}: must have value, unit and source")
    for field in ("value", "unit", "source"):
        if item.get(field) in (None, ""):
            raise fq.InputError(f"{key}: {field} is empty")
    entry = fq.Entry(key, item["value"], str(item["unit"]), str(item["source"]).strip())
    fq.check_source(entry)
    return entry


def load_scenarios(path: Path = DEFAULT_SCENARIOS) -> Scenarios:
    """Read scenarios.yaml; every value is source-checked the same way as the quote inputs."""
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    wages = {}
    for key, body in raw["wages"].items():
        wages[key] = WageOption(
            key,
            str(body["label"]),
            str(body["short"]),
            _entry(f"wages.{key}.wage_inr_per_hour", body["wage_inr_per_hour"]),
            _entry(f"wages.{key}.overhead_factor", body["overhead_factor"]),
        )
    scen = Scenarios(
        target_payback_months=_entry("target_payback_months", raw["target_payback_months"]),
        shifts=_entry("shifts_per_day", raw["shifts_per_day"]),
        days={key: _entry(f"working_days.{key}", item) for key, item in raw["working_days"].items()},
        wages=wages,
        price_factors=_entry("robot_price_factors", raw["robot_price_factors"]),
    )
    if BASE["days"] not in scen.days or BASE["wage"] not in scen.wages:
        raise fq.InputError("scenarios.yaml must keep the base: working_days.six_day and wages.legal_minimum")
    # The page reads the base row and the list-price column; without them it would stop on a bare KeyError.
    if BASE["shifts"] not in scen.shifts.value or BASE["price"] not in scen.price_factors.value:
        raise fq.InputError(
            f"scenarios.yaml must keep the base: {BASE['shifts']} in shifts_per_day and {BASE['price']:g} in robot_price_factors"
        )
    return scen


def overrides(scen: Scenarios, shifts: int, days_key: str, wage_key: str, price: float,
              entries: dict[str, fq.Entry]) -> dict[str, Any]:
    """The input values one scenario changes, keyed like the quote inputs."""
    wage = scen.wages[wage_key]
    return {
        "site.shifts_per_day": shifts,
        "site.working_days_per_year": scen.days[days_key].value,
        "labour.operator_wage_inr_per_hour": wage.wage.value,
        "labour.overhead_factor": wage.overhead.value,
        "robot.capex_per_amr_inr": float(entries["robot.capex_per_amr_inr"].value) * price,
    }


def apply(entries: dict[str, fq.Entry], changes: dict[str, Any]) -> dict[str, fq.Entry]:
    """A copy of the inputs with the changed values; each changed source says it is a scenario."""
    out = dict(entries)
    for key, value in changes.items():
        if key not in out:
            raise fq.InputError(f"scenario changes {key}, which is not a quote input")
        out[key] = dataclasses.replace(out[key], value=value, source=f"scenario override of: {out[key].source}")
    return out


def run(entries: dict[str, fq.Entry], scen: Scenarios, shifts: int, days_key: str, wage_key: str,
        price: float) -> Result:
    """Run the quote tool on one scenario."""
    changed = apply(entries, overrides(scen, shifts, days_key, wage_key, price, entries))
    quote = fq.build_quote(changed)
    tasks, _how = quote.derived["parts moves per year"]
    hours = tasks * float(changed["labour.human_seconds_per_task"].value) / 3600.0
    cost = quote.cost
    return Result(
        shifts=shifts,
        days_key=days_key,
        wage_key=wage_key,
        price=price,
        robots=quote.robots,
        chargers=quote.chargers,
        capex_total_inr=quote.capex_total_inr,
        labour_saving_inr=cost.labour_saving_inr_per_year,
        running_inr=cost.running_cost_inr_per_year,
        net_inr=cost.net_saving_inr_per_year,
        payback_months=quote.payback_months,
        hours_saved=hours,
        cost_per_hour=scen.wages[wage_key].cost_per_hour,
    )


@dataclass(frozen=True)
class BusinessCase:
    scen: Scenarios
    entries: dict[str, fq.Entry]  # the base quote inputs
    base_utilisation: float  # mean busy share of the base fleet, from p10
    grid: dict[tuple[int, str, str, float], Result]  # (shifts, days, wage, price) -> result

    def value(self, key: str) -> Any:
        return self.entries[key].value

    def get(self, shifts: int = BASE["shifts"], days: str = BASE["days"], wage: str = BASE["wage"],
            price: float = BASE["price"]) -> Result:
        return self.grid[(shifts, days, wage, price)]

    def fewest_shifts(self, days: str, wage: str, price: float) -> int | None:
        """Fewest shifts per day whose payback is within the target, or None if even the most fail."""
        target = float(self.scen.target_payback_months.value)
        for shifts in sorted(self.scen.shifts.value):
            payback = self.get(shifts, days, wage, price).payback_months
            if payback is not None and payback <= target:
                return shifts
        return None


def build(entries: dict[str, fq.Entry], scen: Scenarios) -> BusinessCase:
    """Every combination of shifts x working days x wage x robot price."""
    grid = {}
    for shifts, days, wage, price in product(scen.shifts.value, scen.days, scen.wages, scen.price_factors.value):
        grid[(shifts, days, wage, price)] = run(entries, scen, int(shifts), days, wage, float(price))
    base_quote = fq.build_quote(entries)
    chosen = next(row for row in base_quote.search_rows if row.robots == base_quote.robots)
    return BusinessCase(scen, entries, chosen.utilisation_mean, grid)


# ---- the page section -------------------------------------------------------------------------------------

def _months(value: float | None) -> str:
    return "never" if value is None else f"{value:.0f}"


def _price(factor: float) -> str:
    return "list" if factor == 1.0 else f"-{round((1 - factor) * 100)} %"


def render_section(case: BusinessCase) -> str:
    """Markdown for the quote page: tables, break-even points and the honest verdict."""
    scen = case.scen
    target = float(scen.target_payback_months.value)
    days_label = {"six_day": "6 days", "seven_day": "7 days"}
    wages = list(scen.wages)
    prices = list(scen.price_factors.value)
    lines = [
        "## When an AMR pays off in an Indian factory",
        "",
        "Every row below is a full run of this quote tool with only the named inputs changed "
        "(`quote/scenarios.yaml`, run by `tools/business_case.py`). The robot and charger counts are worked out again for each row. "
        f"The target payback is {target:g} months (assumed). "
        "Each row changes only one input from the base quote above.",
        "",
        "| Scenario | Robots | Chargers | Labour saving / year | Net saving / year | Payback (months) |",
        "|---|---|---|---|---|---|",
    ]
    one_at_a_time = [
        ("Base: 2 shifts, 6 days, legal minimum, list price", {}),
        ("1 shift", {"shifts": 1}),
        ("3 shifts", {"shifts": 3}),
    ] + (
        [("7 days a week", {"days": "seven_day"})] if "seven_day" in scen.days else []
    ) + [
        (scen.wages[key].label, {"wage": key}) for key in wages if key != BASE["wage"]
    ] + [
        (f"robot price {_price(p)}", {"price": p}) for p in prices if p != BASE["price"]
    ]
    for name, change in one_at_a_time:
        r = case.get(**{**BASE, **change})
        lines.append(f"| {name} | {r.robots} | {r.chargers} | {inr(r.labour_saving_inr)} | {inr(r.net_inr)} | {_months(r.payback_months)} |")

    lines += [
        "",
        "**Payback in months for every combination** (rows: shifts and days; columns: wage and robot price, "
        + "; ".join(f"{scen.wages[w].short} = {scen.wages[w].label}" for w in wages) + "; "
        f"**bold** = within {target:g} months).",
        "",
        "| Shifts, days | " + " | ".join(f"{scen.wages[w].short}, {_price(p)}" for w in wages for p in prices) + " |",
        "|---|" + "---|" * (len(wages) * len(prices)),
    ]
    for shifts in scen.shifts.value:
        for days in scen.days:
            cells = []
            for w in wages:
                for p in prices:
                    pb = case.get(shifts, days, w, p).payback_months
                    text = _months(pb)
                    cells.append(f"**{text}**" if pb is not None and pb <= target else text)
            lines.append(f"| {shifts}, {days_label.get(days, days)} | " + " | ".join(cells) + " |")

    lines += [
        "",
        "**Break-even employer cost per worked hour** (wage x overhead) for each shift pattern. "
        "Below the first number the robots never pay back; at the second they pay back in the target months. "
        "For comparison, the employer cost per worked hour of each wage: "
        + "; ".join(f"{scen.wages[w].label} Rs {scen.wages[w].cost_per_hour:.0f}" for w in wages) + ".",
        "",
        "| Shifts, days | Hours of work saved / year | " + " | ".join(
            f"Never pays back below ({_price(p)}) | {target:g}-month payback at ({_price(p)})" for p in prices) + " |",
        "|---|---|" + "---|" * (2 * len(prices)),
    ]
    for shifts in scen.shifts.value:
        for days in scen.days:
            cells = []
            for p in prices:
                r = case.get(shifts, days, BASE["wage"], p)
                cells += [f"Rs {r.break_even_cost_per_hour():.0f}", f"Rs {r.break_even_cost_per_hour(target):.0f}"]
            hours = case.get(shifts, days).hours_saved
            lines.append(f"| {shifts}, {days_label.get(days, days)} | {hours:,.0f} | " + " | ".join(cells) + " |")

    lines += [
        "",
        f"**Break-even shift count**: the fewest shifts per day (of {', '.join(str(s) for s in scen.shifts.value)}) "
        f"that pay back within {target:g} months.",
        "",
        "| Wage | Days | " + " | ".join(f"robot price {_price(p)}" for p in prices) + " |",
        "|---|---|" + "---|" * len(prices),
    ]
    for w in wages:
        for days in scen.days:
            cells = []
            for p in prices:
                n = case.fewest_shifts(days, w, p)
                cells.append("none" if n is None else str(n))
            lines.append(f"| {scen.wages[w].label} | {days_label.get(days, days)} | " + " | ".join(cells) + " |")

    lines += ["", "### What this says", ""] + verdict(case) + ["", "### Scenario inputs", "",
                                                                "| Input | Value | Unit | Source |", "|---|---|---|---|"]
    entries = [scen.target_payback_months, scen.shifts, *scen.days.values()]
    for w in scen.wages.values():
        entries += [w.wage, w.overhead]
    entries.append(scen.price_factors)
    for e in entries:
        source = f"**{fq._cell(e.source)}**" if e.assumed else f"`{fq._cell(e.source)}`"
        lines.append(f"| `{e.key}` | {fq._cell(fq._fmt(e.value) if not isinstance(e.value, list) else ', '.join(f'{v:g}' for v in e.value))} | {fq._cell(e.unit)} | {source} |")
    return "\n".join(lines) + "\n"


def verdict(case: BusinessCase) -> list[str]:
    """The honest reading, every number taken from the grid (no number typed in here)."""
    scen = case.scen
    target = float(scen.target_payback_months.value)
    base = case.get()
    max_shifts = max(scen.shifts.value)
    best_days = max(scen.days, key=lambda d: scen.days[d].value)
    low_price = min(scen.price_factors.value)
    upper = max(scen.wages, key=lambda w: scen.wages[w].cost_per_hour)
    asi = "asi_average_worker" if "asi_average_worker" in scen.wages else None
    best_min = case.get(max_shifts, best_days, BASE["wage"], low_price)
    best_upper = case.get(max_shifts, best_days, upper, low_price)
    best_upper_list = case.get(max_shifts, best_days, upper, 1.0)
    orders = float(case.value("site.orders_per_hour"))
    human_s = float(case.value("labour.human_seconds_per_task"))
    hours_per_hour = orders * human_s / 3600.0
    lines = [
        f"- **At the base quote it {'pays off within' if base.payback_months is not None and base.payback_months <= target else 'does not pay off within'} "
        f"the {target:g}-month target.** {base.robots} robots and {base.chargers} charger cost {inr(base.capex_total_inr)}; "
        f"they save {base.hours_saved:,.0f} hours of human work a year, worth {inr(base.labour_saving_inr)} at the legal minimum, "
        f"while robot service costs {inr(base.running_inr)} a year. Payback: {_months(base.payback_months)} months.",
        f"- **Why: the robots replace about one person per shift.** {orders:g} moves an hour x "
        f"{human_s:g} s a move = {hours_per_hour:.1f} person-hours of work per hour, "
        f"so {base.robots} robots costing {inr(base.capex_total_inr)} replace about one worker per shift.",
    ]
    if asi:
        a = scen.wages[asi]
        m = scen.wages[BASE["wage"]]
        lines.append(
            f"- **The legal minimum is not a low guess.** The official average factory worker (ASI 2024-25) costs "
            f"Rs {a.cost_per_hour:.0f} per worked hour against Rs {m.cost_per_hour:.0f} at the Area A legal minimum, "
            f"so payback at average pay is {_months(case.get(wage=asi).payback_months)} months, worse than the base."
        )
    lines += [
        f"- **Running all day helps most.** {max_shifts} shifts, {scen.days[best_days].value} days at the legal minimum: "
        f"{_months(case.get(max_shifts, best_days).payback_months)} months at list price, "
        f"{_months(best_min.payback_months)} months at {_price(low_price)}.",
        f"- **Where it works.** At the upper-bound pay ({scen.wages[upper].label}, Rs {scen.wages[upper].cost_per_hour:.0f} per worked hour), "
        f"{max_shifts} shifts and {scen.days[best_days].value} days: {_months(best_upper_list.payback_months)} months at list price, "
        f"{_months(best_upper.payback_months)} months at {_price(low_price)}. "
        + ("Within" if best_upper.payback_months is not None and best_upper.payback_months <= target else "Still beyond")
        + f" the {target:g}-month target.",
        f"- **Break-even at the base pattern ({BASE['shifts']} shifts, 6 days, list price):** employer cost of "
        f"Rs {base.break_even_cost_per_hour():.0f} per worked hour to ever pay back, "
        f"Rs {base.break_even_cost_per_hour(target):.0f} for a {target:g}-month payback.",
        "- **What would change the answer** (not in these scenarios): more moves per hour for the same robots "
        f"(the fleet is {case.base_utilisation * 100:.0f} % busy), a cheaper robot class than a 1 t tug, a lower service share than "
        f"{float(case.value('running.service_pct_of_capex_per_year')) * 100:g} % of capex a year, or replacing work that is paid more "
        "than a parts mover. Payback here ignores interest, tax and electricity.",
    ]
    return lines


def section(entries: dict[str, fq.Entry], path: Path = DEFAULT_SCENARIOS) -> str:
    """The quote page section, or an empty string when there is no scenarios file."""
    if not Path(path).exists():
        return ""
    case = build(entries, load_scenarios(path))
    # Every row is "the base quote with one change", so the base must BE the quote on the page.
    quote = fq.build_quote(entries)
    if case.get().payback_months != quote.payback_months:
        raise fq.InputError(
            "the business case base (2 shifts, 6 days, legal minimum, list price) differs from the quote inputs; "
            "change scenarios.yaml or tools/business_case.py:BASE together with factory_inputs.yaml"
        )
    return render_section(case)


if __name__ == "__main__":
    print(section(fq.load_inputs()))
