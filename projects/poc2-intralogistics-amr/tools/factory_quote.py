#!/usr/bin/env python3
"""POC2 factory quote: robots needed, chargers needed and the price in rupees (ship-plan step 7).

It reuses two earlier projects unchanged and adds only the glue:
  - p10 AMR quote (projects/p10-amr-quote): the fleet simulator finds the fewest robots, the cost
    model gives capex, labour saving, running cost and payback.
  - p06x charger planner (projects/p06x-charger-planner): a battery simulation finds the fewest
    chargers that keep the parts moves lost to charging under a tolerance.
The only new arithmetic is charger capex and the payback once the chargers are added.

Inputs: quote/factory_inputs.yaml, every value with a unit and a source (a POC2 file line, or "assumed").
Output: quote/factory-quote.md, a one-page quote. Same inputs give the same page.

Run from anywhere (plain Python 3.12, needs PyYAML only):
    python3 projects/poc2-intralogistics-amr/tools/factory_quote.py            # write the page
    python3 projects/poc2-intralogistics-amr/tools/factory_quote.py --check    # exit 1 if the saved page is stale
The page includes the business case (tools/business_case.py, quote/scenarios.yaml) when that file exists.
Exit status: 0 ok, 1 a bad input, a stale page, or no fleet meets the target.
"""

from __future__ import annotations

import argparse
import math
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

POC2 = Path(__file__).resolve().parents[1]
PROJECTS = POC2.parent
P10 = PROJECTS / "p10-amr-quote"
P06X = PROJECTS / "p06x-charger-planner"
DEFAULT_INPUTS = POC2 / "quote" / "factory_inputs.yaml"
DEFAULT_PAGE = POC2 / "quote" / "factory-quote.md"

for _path in (P10 / "src", P10 / "contracts", P06X):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

import p10_types as t  # noqa: E402  (p10 shared types)
from charger_planner.planner import plan as plan_chargers  # noqa: E402  (p06x)
from p10.cost import cost_for, tasks_per_year  # noqa: E402
from p10.fleet_sim import _Distances, search  # noqa: E402  (_Distances: p10's cached shortest routes)
from p10.floor import build_floor  # noqa: E402
from p10.quote import inr  # noqa: E402

ASSUMED = "assumed"
# "path/to/file.ext:123" at the start of a source, or after "; " inside it.
SOURCE_REF_RE = re.compile(r"(?:^|;\s*)([A-Za-z0-9_./-]+\.[A-Za-z0-9]+):(\d+)")
SITE_KEYS = ("orders_per_hour", "shift_hours_per_day", "shifts_per_day", "working_days_per_year")


class InputError(ValueError):
    """An input entry is missing a field or cites a source that does not hold its value."""


@dataclass(frozen=True)
class Entry:
    """One input value with its unit and where it came from."""

    key: str
    value: Any
    unit: str
    source: str

    @property
    def assumed(self) -> bool:
        return self.source.startswith(ASSUMED)


@dataclass(frozen=True)
class FactoryQuote:
    """Everything the quote page shows."""

    site_name: str
    robots: int
    search_rows: list
    cost: Any  # p10 CostResult for the recommended robots
    chargers: int
    chargers_met_tolerance: bool
    charging_policy: str
    charging_loss_pct: float
    charger_capex_total_inr: float
    capex_total_inr: float  # robots plus chargers
    payback_months: float | None  # with the chargers included
    derived: dict[str, tuple[float, str]]  # key -> (value, how it was worked out)


def _number_forms(value: Any) -> list[str]:
    """Ways a number may be written on its source line: 0.5, 2.0, 2 ..."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return []
    forms = {f"{value:g}", repr(value), str(value)}
    if float(value).is_integer():
        forms.add(f"{float(value):.1f}")
    return sorted(forms)


def check_source(entry: Entry, base: Path = POC2) -> None:
    """Refuse a source that is neither "assumed" nor a POC2 file line holding the value."""
    if entry.assumed:
        return
    refs = SOURCE_REF_RE.findall(entry.source)
    if not refs:
        raise InputError(f"{entry.key}: source must start with 'assumed' or cite <file>:<line>, got {entry.source!r}")
    for rel, line_text in refs:
        path = base / rel
        if not path.is_file():
            raise InputError(f"{entry.key}: source file {rel} does not exist")
        lines = path.read_text(encoding="utf-8").splitlines()
        line_no = int(line_text)
        if not 1 <= line_no <= len(lines):
            raise InputError(f"{entry.key}: {rel} has no line {line_no}")
    forms = _number_forms(entry.value)
    if forms:  # a single number: its first cited line must show it
        rel, line_text = refs[0]
        line = (base / rel).read_text(encoding="utf-8").splitlines()[int(line_text) - 1]
        # Whole tokens only: no digit, letter, "_", "." or "-" just before (so 2 is not read out of "P2-3"),
        # and no digit, ".digit" or ",digit" just after (so 1 is not read out of "1,290").
        if not any(re.search(rf"(?<![\w.\-]){re.escape(form)}(?!\d|[.,]\d)", line) for form in forms):
            raise InputError(f"{entry.key}: {rel}:{line_text} does not contain the value {entry.value}")


def load_inputs(path: Path = DEFAULT_INPUTS, base: Path = POC2) -> dict[str, Entry]:
    """Read the inputs file into {"section.key": Entry} (the floor is one entry, "floor")."""
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise InputError(f"{path}: must be a mapping of sections")
    entries: dict[str, Entry] = {}

    def add(key: str, item: Any) -> None:
        if not isinstance(item, dict):
            raise InputError(f"{key}: must have value, unit and source")
        for field in ("value", "unit", "source"):
            if item.get(field) in (None, ""):
                raise InputError(f"{key}: {field} is empty")
        entry = Entry(key, item["value"], str(item["unit"]), str(item["source"]).strip())
        check_source(entry, base)
        entries[key] = entry

    for section, body in raw.items():
        if section == "floor":
            add("floor", body)
            continue
        if not isinstance(body, dict):
            raise InputError(f"{section}: must be a mapping of entries")
        for key, item in body.items():
            add(f"{section}.{key}", item)
    return entries


def _v(entries: dict[str, Entry], key: str) -> Any:
    if key not in entries:
        raise InputError(f"{key} is missing from the inputs file")
    return entries[key].value


# Allowed range of every number the quote reads: (lowest, lowest allowed?, highest, highest allowed?, whole number?).
# p10's own checks live in its file loader (p10_types.load_decisions), which this tool does not use, so they are
# repeated here. The upper limits are assumed caps that keep the two simulators bounded: Q28's seeded probe found
# that sim_hours 1e6 or NaN, shift_hours_per_day NaN and shifts_per_day 1e6 made them build event lists until the
# PC ran out of memory (NaN passes "x < 0" and "x > 24" both, so it must be refused by name).
INPUT_RANGES: dict[str, tuple[float, bool, float, bool, bool]] = {
    "site.orders_per_hour": (0, False, 1000, True, False),
    "site.shift_hours_per_day": (0, False, 24, True, False),
    "site.shifts_per_day": (1, True, 3, True, True),
    "site.working_days_per_year": (1, True, 366, True, True),
    "robot.speed_m_per_s": (0, False, 5, True, False),
    "robot.load_unload_s": (0, True, 3600, True, False),
    "robot.availability": (0, False, 1, True, False),
    "robot.capex_per_amr_inr": (0, True, 1e9, True, False),
    "labour.operator_wage_inr_per_hour": (0, True, 1e5, True, False),
    "labour.overhead_factor": (1, True, 10, True, False),
    "labour.human_seconds_per_task": (0, False, 3600, True, False),
    "running.service_pct_of_capex_per_year": (0, True, 1, True, False),
    "fleet_search.sim_hours": (0, False, 168, True, False),
    "fleet_search.warmup_hours": (0, True, 168, False, False),
    "fleet_search.peak_factor": (1, True, 10, True, False),
    "fleet_search.random_seed": (0, True, 2**31 - 1, True, True),
    "fleet_search.max_robots": (1, True, 50, True, True),
    "fleet_search.utilisation_target": (0, False, 1, True, False),
    "battery.capacity_wh": (0, False, 1e6, True, False),
    "battery.drive_power_w": (0, True, 1e5, True, False),
    "battery.idle_power_w": (0, True, 1e5, True, False),
    "battery.start_soc": (0, True, 1, True, False),
    "battery.knee_soc": (0, False, 1, False, False),
    "battery.taper_end_fraction": (0, False, 1, True, False),
    "battery.reserve_soc": (0, True, 1, True, False),
    "battery.critical_soc": (0, True, 1, True, False),
    "dock.charger_power_w": (0, False, 1e6, True, False),
    "dock.max_chargers": (1, True, 20, True, True),
    "dock.charger_capex_inr": (0, True, 1e9, True, False),
    "policy.threshold_below_soc": (0, True, 1, True, False),
    "policy.threshold_to_soc": (0, True, 1, True, False),
    "policy.opportunity_below_soc": (0, True, 1, True, False),
    "policy.opportunity_to_soc": (0, True, 1, True, False),
    "policy.scheduled_window_length_s": (0, True, 86400, True, False),
    "policy.scheduled_to_soc": (0, True, 1, True, False),
    "planner.loss_tolerance_pct": (0, True, 100, True, False),
    "planner.replications": (1, True, 50, True, True),
}


def check_input_ranges(entries: dict[str, Entry]) -> None:
    """Refuse a missing, non-finite, non-whole or out-of-range number before any simulator runs."""
    for key, (low, low_ok, high, high_ok, whole) in INPUT_RANGES.items():
        value = _v(entries, key)
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise InputError(f"{key}: must be a finite number, got {value!r}")
        if whole and not float(value).is_integer():
            raise InputError(f"{key}: must be a whole number, got {value!r}")
        above = value >= low if low_ok else value > low
        below = value <= high if high_ok else value < high
        if not (above and below):
            raise InputError(
                f"{key}: must be {'from' if low_ok else 'above'} {low:g} {'to' if high_ok else 'and below'} {high:g}, got {value!r}"
            )
    hours = float(_v(entries, "site.shift_hours_per_day")) * int(_v(entries, "site.shifts_per_day"))
    if hours > 24:
        raise InputError(f"site: shift_hours_per_day x shifts_per_day is {hours:g} h, more than a day")
    if _v(entries, "fleet_search.warmup_hours") >= _v(entries, "fleet_search.sim_hours"):
        raise InputError("fleet_search.warmup_hours must be less than fleet_search.sim_hours")


def p10_decisions(entries: dict[str, Entry]) -> t.Decisions:
    """The p10 decisions object, built from the inputs (no p10 decisions file is read)."""
    return t.Decisions(
        currency="INR",
        robot=t.RobotDecisions(
            speed_m_per_s=float(_v(entries, "robot.speed_m_per_s")),
            load_unload_s=float(_v(entries, "robot.load_unload_s")),
            availability=float(_v(entries, "robot.availability")),
            capex_per_amr_inr=float(_v(entries, "robot.capex_per_amr_inr")),
        ),
        labour=t.LabourDecisions(
            operator_wage_inr_per_hour=float(_v(entries, "labour.operator_wage_inr_per_hour")),
            overhead_factor=float(_v(entries, "labour.overhead_factor")),
            human_seconds_per_task=float(_v(entries, "labour.human_seconds_per_task")),
        ),
        running=t.RunningDecisions(
            service_pct_of_capex_per_year=float(_v(entries, "running.service_pct_of_capex_per_year")),
        ),
        sim=t.SimDecisions(
            sim_hours=float(_v(entries, "fleet_search.sim_hours")),
            warmup_hours=float(_v(entries, "fleet_search.warmup_hours")),
            peak_factor=float(_v(entries, "fleet_search.peak_factor")),
            random_seed=int(_v(entries, "fleet_search.random_seed")),
            max_robots=int(_v(entries, "fleet_search.max_robots")),
            utilisation_target=float(_v(entries, "fleet_search.utilisation_target")),
        ),
    )


def p10_floor(entries: dict[str, Entry]):
    """The p10 floor graph and site profile: the floor entry plus the four site values."""
    floor = dict(_v(entries, "floor"))
    for key in SITE_KEYS:
        floor[key] = _v(entries, f"site.{key}")
    return build_floor(floor)


def mean_trip_to_charger_s(graph, speed_m_per_s: float) -> float:
    """One-way drive time to the nearest charger, averaged over the pick stations and docks."""
    chargers = graph.nodes_of(t.NodeKind.CHARGER)
    if not chargers:
        raise InputError("floor: list at least one charger")
    work = graph.nodes_of(t.NodeKind.PICK) + graph.nodes_of(t.NodeKind.DOCK)
    if not work:
        raise InputError("floor: list at least one pick station or dock")
    distances = _Distances(graph)
    metres = [min(distances.metres(node.id, c.id) for c in chargers) for node in work]
    return sum(metres) / len(metres) / speed_m_per_s


def p06x_config(entries: dict[str, Entry], robots: int, busy_s_per_task: float, trip_s: float) -> dict:
    """The flat {"section.key": value} dict the p06x planner reads, from the inputs and the p10 result."""
    cfg: dict[str, Any] = {}
    for key, entry in entries.items():
        section = key.split(".", 1)[0]
        if section in ("battery", "policy") or key in ("dock.charger_power_w", "dock.max_chargers",
                                                        "planner.loss_tolerance_pct"):
            cfg[key] = entry.value
    shift_s = float(_v(entries, "site.shift_hours_per_day")) * 3600.0
    shifts = int(_v(entries, "site.shifts_per_day"))
    # The shifts run back to back, so the charger simulation covers the whole working day, not one shift: an
    # 8 h run for a 3-shift floor started every robot near full and never saw the second and third shift
    # drain it, so chargers came out too few (CodeRabbit, 2026-11-29). The break windows repeat each shift.
    windows = [float(start) + k * shift_s for k in range(shifts) for start in cfg["policy.scheduled_window_starts_s"]]
    cfg.update({
        "fleet.robots": robots,
        "workload.tasks_per_hour": float(_v(entries, "site.orders_per_hour")),
        "workload.mean_task_s": busy_s_per_task,
        "workload.horizon_s": shift_s * shifts,
        "policy.scheduled_window_starts_s": windows,
        "workload.replications": int(_v(entries, "planner.replications")),
        "dock.trip_s": trip_s,
    })
    return cfg


def build_quote(entries: dict[str, Entry]) -> FactoryQuote:
    """Run p10 (robots, rupees) then p06x (chargers) and add the charger capex."""
    check_input_ranges(entries)
    decisions = p10_decisions(entries)
    graph, site = p10_floor(entries)

    rows = search(graph, site, decisions)
    meeting = [row for row in rows if row.meets_target]
    if not meeting:
        raise InputError(f"no fleet of up to {decisions.sim.max_robots} robots meets the target; raise fleet_search.max_robots")
    chosen = min(meeting, key=lambda row: row.robots)
    cost = cost_for(chosen.robots, site, decisions)

    # Busy seconds per move, from p10's own result: busy robot-hours per hour / moves per hour.
    busy_s_per_task = chosen.utilisation_mean * chosen.robots * 3600.0 / chosen.throughput_per_hour
    trip_s = mean_trip_to_charger_s(graph, decisions.robot.speed_m_per_s)
    charger_plan = plan_chargers(p06x_config(entries, chosen.robots, busy_s_per_task, trip_s))
    rec = charger_plan["recommendation"]
    chargers = int(rec["chargers"])

    charger_capex = chargers * float(_v(entries, "dock.charger_capex_inr"))
    capex_total = cost.capex_total_inr + charger_capex
    net = cost.net_saving_inr_per_year
    payback = capex_total / (net / 12.0) if net > 0 else None

    return FactoryQuote(
        site_name=graph.name,
        robots=chosen.robots,
        search_rows=rows,
        cost=cost,
        chargers=chargers,
        chargers_met_tolerance=bool(rec["met"]),
        charging_policy=str(rec["policy"]),
        charging_loss_pct=float(rec["throughput_loss_pct_mean"]),
        charger_capex_total_inr=charger_capex,
        capex_total_inr=capex_total,
        payback_months=payback,
        derived={
            "parts moves per year": (tasks_per_year(site), "orders_per_hour x shift hours x shifts x days (p10 cost.tasks_per_year)"),
            "busy seconds per move": (busy_s_per_task, "p10 utilisation x robots x 3600 / moves per hour, for the chosen fleet"),
            "drive to charger, one way (s)": (trip_s, "shortest aisle route from machine A and line B to the charger, averaged, / speed"),
            "charger simulation length (s)": (float(_v(entries, "site.shift_hours_per_day")) * 3600.0 * int(_v(entries, "site.shifts_per_day")), "shift_hours_per_day x shifts_per_day x 3600 (shifts back to back)"),
        },
    )


def _fmt(value: Any) -> str:
    if isinstance(value, float):
        return f"{value:g}"
    if isinstance(value, dict):
        return "see the file"
    return str(value)


def _cell(text: str) -> str:
    return text.replace("|", "/").replace("\n", " ")


def render_page(quote: FactoryQuote, entries: dict[str, Entry], business_section: str = "") -> str:
    """The quote page as Markdown. Deterministic: no dates, no timings.

    business_section (tools/business_case.py) goes right after the answer table.
    """
    cost = quote.cost
    assumed = [e for e in entries.values() if e.assumed]
    payback = "never (net saving is not positive)" if quote.payback_months is None else f"{quote.payback_months:.1f} months"
    lines = [
        f"# Factory quote: {quote.site_name}",
        "",
        "> **ASSUMED PRICES, NOT A REAL QUOTE.** "
        f"{len(assumed)} of {len(entries)} inputs are assumed. The sourced prices are a marketplace list price and the legal minimum wage, not a vendor quote or a payroll. "
        "Replace them with a vendor quote and the buyer's figures before sending this to anyone.",
        "",
        "Written by `tools/factory_quote.py` from `quote/factory_inputs.yaml` (POC2 ship-plan step 7). "
        "Robots: p10 fleet simulator. Chargers: p06x charger planner. Do not edit by hand; run `make quote`.",
        "",
        "## Answer",
        "",
        "| Item | Value |",
        "|---|---|",
        f"| Robots needed | **{quote.robots}** |",
        f"| Chargers needed | **{quote.chargers}** ({quote.charging_policy} charging, "
        f"{quote.charging_loss_pct:.2f} % of moves lost to charging"
        f"{'' if quote.chargers_met_tolerance else ', tolerance NOT met'}) |",
        f"| Robot capex | {inr(cost.capex_total_inr)} |",
        f"| Charger capex | {inr(quote.charger_capex_total_inr)} |",
        f"| **Total capex (one time)** | **{inr(quote.capex_total_inr)}** |",
        f"| Labour saving per year | {inr(cost.labour_saving_inr_per_year)} |",
        f"| Running cost per year (robot service) | {inr(cost.running_cost_inr_per_year)} |",
        f"| Net saving per year | {inr(cost.net_saving_inr_per_year)} |",
        f"| **Payback** | **{payback}** |",
        "",
    ]
    if business_section:
        lines += [business_section.rstrip("\n"), ""]
    lines += [
        "## Robots: fleet sizes tried",
        "",
        "| Robots | Moves per hour | Mean utilisation | Unserved | Meets target |",
        "|---|---|---|---|---|",
    ]
    for row in quote.search_rows:
        lines.append(
            f"| {row.robots} | {row.throughput_per_hour:.1f} | {row.utilisation_mean * 100:.1f} % "
            f"| {row.unserved} | {'yes' if row.meets_target else 'no'} |"
        )
    lines += ["", "## Worked out from the inputs", "", "| Value | Number | How |", "|---|---|---|"]
    for name, (number, how) in quote.derived.items():
        shown = f"{number:,.0f}" if float(number).is_integer() else f"{number:,.1f}"
        lines.append(f"| {name} | {shown} | {_cell(how)} |")
    lines += ["", "## Every input", "", "| Input | Value | Unit | Source |", "|---|---|---|---|"]
    for entry in entries.values():
        source = f"**{_cell(entry.source)}**" if entry.assumed else f"`{_cell(entry.source)}`"
        lines.append(f"| `{entry.key}` | {_cell(_fmt(entry.value))} | {_cell(entry.unit)} | {source} |")
    lines += [
        "",
        "## Not real yet",
        "",
        "- The AMR price is one marketplace list price and the wage is the central legal minimum (`quote/sources.md`); a vendor quote and the buyer's payroll replace both. Charger price and service share are still assumed.",
        "- The factory is POC2's plant v2 (31 x 16 m): 5 pick stations, 3 drop points and charger_1 from `factory_stations.yaml` and `docking.yaml`; the lanes between them are drawn by hand, and p10 picks any pick-drop pair, not only the 5 parts flows.",
        "- Speed is the average measured over 8 legs of the parts flows in the simulator (0.21 m/s, `quote/measured-speed-2026-12-03.md`), with the simulator's workers and forklift; a real floor with more traffic is slower, a tuned robot faster.",
        "- Both simulators are simple: no traffic between robots, no breakdowns, one part per move. The battery model is not from a datasheet (POC2's robot has no battery model).",
        "- Charger service, electricity, installation, interest and tax are not counted. Payback is capex divided by net saving per month.",
    ]
    return "\n".join(lines) + "\n"


def build_page(entries: dict[str, Entry], scenarios: Path | None = None) -> str:
    """The full page: the quote, plus the business case when a scenarios file exists."""
    import business_case  # local import: business_case imports this module

    path = business_case.DEFAULT_SCENARIOS if scenarios is None else scenarios
    return render_page(build_quote(entries), entries, business_case.section(entries, path))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="POC2 factory quote: robots, chargers, rupees.")
    parser.add_argument("--inputs", type=Path, default=DEFAULT_INPUTS)
    parser.add_argument("--out", type=Path, default=DEFAULT_PAGE)
    parser.add_argument("--scenarios", type=Path, default=None,
                        help="business case scenarios (default quote/scenarios.yaml; a missing file skips the section)")
    parser.add_argument("--check", action="store_true", help="exit 1 if the saved page differs from a fresh build")
    args = parser.parse_args(argv)
    if args.scenarios is not None and not args.scenarios.exists():
        # Only the default file may be missing (then the section is skipped); a named file must exist,
        # or a typo would silently drop the business case from the page.
        print(f"error: scenarios file {args.scenarios} does not exist", file=sys.stderr)
        return 1
    try:
        entries = load_inputs(args.inputs)
        page = build_page(entries, args.scenarios)
    except (InputError, ValueError, KeyError, OSError, yaml.YAMLError) as err:
        print(f"error: {err}", file=sys.stderr)
        return 1
    if args.check:
        saved = args.out.read_text(encoding="utf-8") if args.out.exists() else ""
        if saved != page:
            print(f"stale: {args.out} differs from a fresh build; run make quote", file=sys.stderr)
            return 1
        print(f"up to date: {args.out}")
        return 0
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(page, encoding="utf-8")
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
