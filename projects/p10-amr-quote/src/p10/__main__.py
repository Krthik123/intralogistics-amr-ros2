"""Command-line entry point: python3 -m p10 quote|world (run from projects/p10-amr-quote with PYTHONPATH=src).

Exit status: 0 success, 1 a decisions, floor or file error, 2 refused because a rupee value is empty.
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import replace
from pathlib import Path

import yaml

from . import quote as q

t = q.t  # the shared contracts module (contracts/p10_types.py)

EXIT_OK = 0
EXIT_ERROR = 1
EXIT_REFUSED = 2


def _print_search(rows: list) -> None:
    print(f"{'robots':>6}  {'throughput/h':>12}  {'utilisation':>11}  {'unserved':>8}  meets target")
    for row in rows:
        print(
            f"{row.robots:>6}  {row.throughput_per_hour:>12.1f}  {row.utilisation_mean * 100:>10.1f}%"
            f"  {row.unserved:>8}  {'yes' if row.meets_target else 'no'}"
        )


def _cmd_quote(args: argparse.Namespace) -> int:
    decisions_path = Path(args.decisions)
    try:
        decisions = t.load_decisions(decisions_path)
    except (t.DecisionsError, yaml.YAMLError, OSError) as err:
        print(f"error: {err}", file=sys.stderr)
        return EXIT_ERROR

    if args.seed is not None:
        decisions = replace(decisions, sim=replace(decisions.sim, random_seed=args.seed))

    missing = decisions.missing_for_quote()
    if missing:
        for key in missing:
            print(f"refused: {key} is empty")
        print("no quote written: fill the rupee values from a vendor quote or the buyer (decisions.yaml)")
        return EXIT_REFUSED

    # Imported here so the refusal above works before the floor and simulator modules are needed.
    from .cost import cost_for  # C2
    from .fleet_sim import search  # C2
    from .floor import load_floor  # C1

    try:
        graph, site = load_floor(Path(args.floor))
    except (ValueError, OSError) as err:
        print(f"error: {err}", file=sys.stderr)
        return EXIT_ERROR

    rows = search(graph, site, decisions)
    _print_search(rows)
    meeting = [row.robots for row in rows if row.meets_target]
    cost = cost_for(min(meeting), site, decisions) if meeting else None

    # A decisions file whose name has "demo" in it holds example rupee values, so the page says so.
    example = "demo" in decisions_path.name
    try:
        report = q.build_report(
            graph.name, site, rows, cost, decisions, example_inputs=example
        )
    except ValueError as err:
        print(f"error: {err}", file=sys.stderr)
        return EXIT_ERROR

    for path in q.write_report(report, args.out, example_inputs=example):
        print(f"wrote {path}")
    return EXIT_OK


def _cmd_world(args: argparse.Namespace) -> int:
    from .floor import load_floor  # C1
    from .world_sdf import graph_to_sdf  # C1

    try:
        graph, _site = load_floor(Path(args.floor))
    except (ValueError, OSError) as err:
        print(f"error: {err}", file=sys.stderr)
        return EXIT_ERROR

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(graph_to_sdf(graph), encoding="utf-8")
    print(f"wrote {out}")
    return EXIT_OK


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python3 -m p10", description="AMR quote in rupees (P10).")
    sub = parser.add_subparsers(dest="command", required=True)

    quote = sub.add_parser("quote", help="write report.json and quote.html for one floor")
    quote.add_argument("floor", help="floor file (JSON), see contracts/p10_types.py FLOOR_FILE_FORMAT")
    quote.add_argument("--decisions", required=True, help="decisions file (YAML), see contracts/decisions.yaml")
    quote.add_argument("--out", required=True, help="folder to write report.json and quote.html into")
    quote.add_argument("--seed", type=int, default=None, help="override sim.random_seed for this run")
    quote.set_defaults(func=_cmd_quote)

    world = sub.add_parser("world", help="write the floor as a Gazebo SDF world (PC check only)")
    world.add_argument("floor", help="floor file (JSON)")
    world.add_argument("--out", required=True, help="output file, for example out/floor_small.sdf")
    world.set_defaults(func=_cmd_world)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
