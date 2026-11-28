# Robot charger and battery planner

A fleet supervisor's question, answered by a simulation: when should each warehouse robot charge, and how many chargers does the site need? See [SPEC.md](SPEC.md) for the job, the done checks and what is not real yet.

## Install

Python 3.12, CPU only.

```bash
cd projects/p06x-charger-planner
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

## Run

```bash
bash demo/run_demo.sh
```

Writes `results/demo_result.json` (validated against `contracts/output.schema.json`) and `results/demo_report.html` (open in a browser). Change inputs in `contracts/decisions.yaml`; every value has a unit and a source.

## Test

```bash
.venv/bin/python -m pytest projects/p06x-charger-planner    # from the repo root
.venv/bin/python -m pytest                                  # from this folder
```

21 tests, no skips. Coverage of the learning cards: `python3 projects/poc-shared/tools/check_learning_coverage.py`.

## Results (demo inputs, synthetic arrivals, 5 seeds)

Fleet of 12 robots, 240 tasks per hour, 8-hour shift, 600 Wh batteries, 1 kW chargers, 60 s trip. Baseline (no energy limit): 1889.4 tasks completed on average.

Recommended: **3 chargers, threshold policy**, throughput loss 0.05 % against a 2 % tolerance.

| policy | fewest chargers meeting 2 % | loss at that count (%) |
|---|---|---|
| threshold | 3 | 0.05 |
| opportunity | 3 | 0.76 |
| scheduled | 7 | 0.12 |

Loss by charger count, threshold policy (mean over 5 seeds):

| chargers | 1 | 2 | 3 | 4 | 8 |
|---|---|---|---|---|---|
| loss % | 42.55 | 14.49 | 0.05 | 0.10 | 0.04 |
| charger use % | 76.3 | 75.9 | 63.7 | 48.2 | 24.1 |
| queue wait s | 8364 | 2785 | 401 | 92 | 0 |

With one charger, opportunity charging drains robots to zero for about 1180 robot-seconds on average; with three or more, no robot reaches zero. Scheduled windows (30 min at 2 h, 4 h, 6 h) need seven chargers: all charging is squeezed into short windows, so queues form at each opening. Robots never reach zero charge for two or more chargers, so the cost shows up as lost tasks, not depletion. The queue mechanism is inferred from the queue-wait column; it was not isolated by a separate experiment.

These numbers come from synthetic arrivals and assumed battery values. They show how the tool behaves; they do not describe any warehouse.

## Layout

- `contracts/`: `types.py` (typed inputs and results), `decisions.yaml` (every tunable), `output.schema.json` (result contract)
- `charger_planner/`: `battery.py`, `policies.py`, `sim.py`, `planner.py`, `report.py`, `cli.py`
- `test_battery_policies.py`, `test_sim_planner.py`: tests
- `demo/run_demo.sh`: the one-command demo
- `learn/overview.md` and `learn/algorithms/`: how it works, one card per file
- `BUILD_REPORT.md`: check output and measured results at build time
