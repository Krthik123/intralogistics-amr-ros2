#!/usr/bin/env bash
# Runs the charger planner on contracts/decisions.yaml and writes results/demo_result.json and results/demo_report.html.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$HERE"
if [ -x ".venv/bin/python" ]; then PY=".venv/bin/python"; else PY="${PYTHON:-python3}"; fi
mkdir -p results
"$PY" -m charger_planner.cli \
  --decisions contracts/decisions.yaml \
  --json results/demo_result.json \
  --html results/demo_report.html
