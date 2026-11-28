"""Build the quote report from the search rows and cost result, then write report.json and quote.html.

No money is worked out here. The search rows come from fleet_sim.search (C2) and the rupee figures
come in as a CostResult from cost.cost_for (C2). This module checks them against each other,
lists the assumptions, and lays the result out for a person to read.
"""

from __future__ import annotations

import html
import json
import sys
from pathlib import Path
from typing import Any

# The shared types live in contracts/, which is not a package. Put that folder on the path once.
_CONTRACTS = Path(__file__).resolve().parents[2] / "contracts"
if str(_CONTRACTS) not in sys.path:
    sys.path.insert(0, str(_CONTRACTS))

import p10_types as t  # noqa: E402

SCHEMA_VERSION = "1"
EXAMPLE_BANNER = "EXAMPLE INPUTS, NOT A QUOTE"
RUPEE = "₹"  # the rupee sign

# Copied from SPEC.md section 8 ("What is not real yet"), one line each.
NOT_REAL = [
    "No ROS, Gazebo or robot runs in the core. The simulator is a simple discrete-event model in Python. It does not model traffic jams, aisle crossings, collisions or charging. Its throughput is an estimate.",
    "One order equals one tote move from a pick station to a dock. Real orders can have many lines, and totes can go to shelves. Not modelled.",
    "No real site, vendor or price. Every rupee number is typed by a person. The example numbers are not sourced and are not market prices.",
    "Labour saving uses a simple rule: tote moves per year times the time a person needs per move, times the wage with overhead. It ignores breaks, absence, training and the people who stay for other work.",
    "Payback is a simple division (capex divided by net saving per month). It ignores interest, depreciation, tax, price drops, and the ramp-up of a new site.",
    "The Gazebo world is a box floor with the aisles and stations. Shelves are boxes, not racking. No safety certification (ISO 3691-4 is not checked) and the tool must not be used near people.",
    "No PDF. The quote is HTML and JSON. A PDF needs a converter that is not chosen yet.",
    "No Indian wage data is built in. The wage is an input from the buyer.",
    "Not checked against the proposal's sales evidence. Warehousing growth (Knight Frank, Second-hand) is not used in any number here.",
    "Robot speed, load and unload time, availability, human seconds per tote move and the service percentage are coder defaults. They are not measured on a site.",
]


def inr(amount: float) -> str:
    """Format rupees with the sign and Indian digit grouping: 150000 gives ₹1,50,000."""
    whole = int(round(abs(amount)))
    digits = str(whole)
    if len(digits) > 3:
        head, tail = digits[:-3], digits[-3:]
        groups: list[str] = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        digits = ",".join(groups + [tail])
    sign = "-" if amount < 0 else ""
    return f"{sign}{RUPEE}{digits}"


def _assumptions(site: t.SiteProfile, decisions: t.Decisions, example_inputs: bool) -> list[str]:
    r, lab, run, sim = decisions.robot, decisions.labour, decisions.running, decisions.sim
    items = [
        f"Orders: {site.orders_per_hour:g} an hour on average, from the floor file. Each order is one tote move.",
        f"Shifts: {site.shifts_per_day} shift(s) of {site.shift_hours_per_day:g} hours a day, {site.working_days_per_year} working days a year, from the floor file.",
        f"Robot speed {r.speed_m_per_s:g} m/s on a straight aisle (coder default, not sourced).",
        f"Load and unload {r.load_unload_s:g} s at each stop (coder default, not sourced).",
        f"Robot availability {r.availability:g} (coder default, not sourced).",
        f"Overhead factor {lab.overhead_factor:g} on the wage (coder default; replace with the buyer's HR figure).",
        f"A person takes {lab.human_seconds_per_task:g} s per tote move (coder default; time it on the buyer's floor).",
        f"Service and spares {run.service_pct_of_capex_per_year:g} of capex per robot per year (coder default; a vendor contract replaces it).",
        f"Simulated {sim.sim_hours:g} hours per run, first {sim.warmup_hours:g} hours not counted; busiest hour at {sim.peak_factor:g} times the average rate.",
        f"A fleet is enough when every order is served and mean utilisation is at or below {sim.utilisation_target:g}.",
        f"Random seed {sim.random_seed} (the same seed gives the same report).",
    ]
    if example_inputs:
        items.append(
            f"The rupee values (capex per robot and operator wage) are {EXAMPLE_BANNER.lower()}: they are example numbers, not sourced prices or wages."
        )
    else:
        items.append("The rupee values (capex per robot and operator wage) were typed into decisions.yaml by a person.")
    return items


def build_report(
    site_name: str,
    site: t.SiteProfile,
    search_rows: list[t.SearchRow],
    cost: t.CostResult | None,
    decisions: t.Decisions,
    *,
    example_inputs: bool = False,
) -> t.Report:
    """Fill the Report. Refuses when a rupee value is empty or when the cost does not match the search."""
    missing = decisions.missing_for_quote()
    if missing:
        raise ValueError(f"refused: {missing[0]} is empty")

    meeting = [row.robots for row in search_rows if row.meets_target]
    recommended = min(meeting) if meeting else None
    if recommended is None and cost is not None:
        raise ValueError("a cost was given but no fleet size meets the target")
    if recommended is not None and cost is None:
        raise ValueError(f"fleet of {recommended} meets the target, so a cost result is required")
    if cost is not None and cost.robots != recommended:
        raise ValueError(f"cost is for {cost.robots} robots but the recommended fleet is {recommended}")

    return t.Report(
        schema_version=SCHEMA_VERSION,
        site_name=site_name,
        site=site,
        search=list(search_rows),
        recommended_robots=recommended,
        cost=cost,
        assumptions=_assumptions(site, decisions, example_inputs),
        not_real=list(NOT_REAL),
    )


def _payback_text(months: float | None) -> str:
    if months is None:
        return "not paid back (net saving is not positive)"
    return f"{months:.1f} months"


def _render_html(report: t.Report, example_inputs: bool) -> str:
    e = html.escape
    rows_by_robots = {row.robots: row for row in report.search}
    parts: list[str] = [
        "<!doctype html>",
        '<html lang="en"><head><meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        f"<title>AMR quote: {e(report.site_name)}</title>",
        "<style>",
        "body{font-family:system-ui,sans-serif;margin:16px;max-width:880px;color:#1a1a1a;background:#fff}",
        "h1{font-size:1.5em}h2{font-size:1.15em;margin-top:1.4em}",
        "table{border-collapse:collapse;width:100%}td,th{border:1px solid #bbb;padding:4px 8px;text-align:right}",
        "th:first-child,td:first-child{text-align:left}",
        ".banner{background:#fff3cd;border:2px solid #b58900;padding:8px;font-weight:bold}",
        ".figs td:last-child{font-weight:bold}",
        "@media (max-width:600px){table{font-size:0.9em}}",
        "</style></head><body>",
    ]
    if example_inputs:
        parts.append(f'<p class="banner">{e(EXAMPLE_BANNER)}</p>')
    parts.append(f"<h1>AMR quote: {e(report.site_name)}</h1>")

    if report.recommended_robots is None or report.cost is None:
        parts.append(
            "<p><strong>No fleet size up to the search limit meets the target.</strong> "
            "No rupee figure is given.</p>"
        )
    else:
        cost = report.cost
        chosen = rows_by_robots[report.recommended_robots]
        parts.append(f"<p><strong>Recommended: {cost.robots} robots.</strong></p>")
        parts.append('<table class="figs">')
        figures = [
            ("Throughput per hour", f"{chosen.throughput_per_hour:.1f} tote moves"),
            ("Mean robot utilisation", f"{chosen.utilisation_mean * 100:.1f} %"),
            ("Capex (one-time)", inr(cost.capex_total_inr)),
            ("Labour saving per year", inr(cost.labour_saving_inr_per_year)),
            ("Running cost per year", inr(cost.running_cost_inr_per_year)),
            ("Net saving per year", inr(cost.net_saving_inr_per_year)),
            ("Payback", _payback_text(cost.payback_months)),
        ]
        for label, value in figures:
            parts.append(f"<tr><td>{e(label)}</td><td>{e(value)}</td></tr>")
        parts.append("</table>")

    parts.append("<h2>Search over fleet sizes</h2>")
    parts.append('<table><tr><th>Robots</th><th>Throughput per hour</th><th>Mean utilisation</th>'
                 '<th>Unserved orders</th><th>Meets target</th></tr>')
    for row in report.search:
        parts.append(
            f"<tr><td>{row.robots}</td><td>{row.throughput_per_hour:.1f}</td>"
            f"<td>{row.utilisation_mean * 100:.1f} %</td><td>{row.unserved}</td>"
            f"<td>{'yes' if row.meets_target else 'no'}</td></tr>"
        )
    parts.append("</table>")

    parts.append("<h2>Assumptions</h2><ul>")
    parts.extend(f"<li>{e(item)}</li>" for item in report.assumptions)
    parts.append("</ul>")

    parts.append("<h2>Not real yet</h2><ul>")
    parts.extend(f"<li>{e(item)}</li>" for item in report.not_real)
    parts.append("</ul>")
    parts.append(f"<p><small>Generated by {e(report.generated_by)}, report schema {e(report.schema_version)}.</small></p>")
    parts.append("</body></html>")
    return "\n".join(parts) + "\n"


def write_report(report: t.Report, out_dir: str | Path, *, example_inputs: bool = False) -> list[Path]:
    """Write report.json (the same keys as Report.to_dict) and quote.html. Returns the two paths."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    payload: dict[str, Any] = report.to_dict()
    json_path = out / "report.json"
    json_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    html_path = out / "quote.html"
    html_path.write_text(_render_html(report, example_inputs), encoding="utf-8")
    return [json_path, html_path]
