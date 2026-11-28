#!/usr/bin/env bash
# Runs the demo commands from demo/demo_script.md in order. Stops at the first failure,
# except the refusal in shot 2, which must exit with status 2. Run from any folder.
set -euo pipefail

cd "$(dirname "$0")/.."
export PYTHONPATH=src

echo "== shot 1: the sample floor"
cat examples/floor_small.json

echo "== shot 2: the refusal (status 2 expected)"
set +e
python3 -m p10 quote examples/floor_small.json --decisions contracts/decisions.yaml --out out/
status=$?
set -e
if [ "$status" -ne 2 ]; then
  echo "shot 2 expected status 2 for the empty rupee values, got $status" >&2
  exit 1
fi

echo "== shot 3: the full quote with example rupee values"
python3 -m p10 quote examples/floor_small.json --decisions examples/decisions.demo.yaml --out out/

echo "== shot 4: open out/quote.html in a browser (not run here)"

echo "== shot 5: change the operator wage and run again"
mkdir -p out
sed 's/operator_wage_inr_per_hour: 250/operator_wage_inr_per_hour: 300/' \
  examples/decisions.demo.yaml > out/decisions.demo-wage-300.yaml
python3 -m p10 quote examples/floor_small.json --decisions out/decisions.demo-wage-300.yaml --out out/wage-300/

echo "demo done"
