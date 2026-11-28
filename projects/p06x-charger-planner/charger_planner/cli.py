"""Command line entry point: reads decisions.yaml, runs the planner, writes JSON and HTML."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import jsonschema
import yaml

from charger_planner.planner import plan
from charger_planner.report import build_html

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DECISIONS = PROJECT_ROOT / "contracts" / "decisions.yaml"
DEFAULT_SCHEMA = PROJECT_ROOT / "contracts" / "output.schema.json"


def load_decisions(path: Path) -> dict:
    """Read decisions.yaml and return {"section.key": value} for every tunable."""
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    flat = {}
    for section, entries in raw.items():
        for key, entry in entries.items():
            if "value" not in entry:
                raise ValueError(f"{path}: {section}.{key} has no value")
            flat[f"{section}.{key}"] = entry["value"]
    return flat


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--decisions", type=Path, default=DEFAULT_DECISIONS)
    parser.add_argument("--schema", type=Path, default=DEFAULT_SCHEMA)
    parser.add_argument("--json", type=Path, required=True, help="where to write the result JSON")
    parser.add_argument("--html", type=Path, required=True, help="where to write the HTML report")
    args = parser.parse_args(argv)

    result = plan(load_decisions(args.decisions))
    schema = json.loads(args.schema.read_text(encoding="utf-8"))
    jsonschema.validate(instance=result, schema=schema)

    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    args.html.parent.mkdir(parents=True, exist_ok=True)
    args.html.write_text(build_html(result), encoding="utf-8")

    rec = result["recommendation"]
    print(f"baseline completed (mean): {result['baseline_completed_mean']:.1f}")
    for p in rec["per_policy"]:
        print(f"  {p['policy']:<12} min chargers: {p['min_chargers']}  loss: {p['throughput_loss_pct_mean']}")
    print(f"recommendation met={rec['met']} policy={rec['policy']} chargers={rec['chargers']}")
    print(f"wrote {args.json} and {args.html}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
