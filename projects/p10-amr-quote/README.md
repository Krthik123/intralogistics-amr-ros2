# P10: AMR quote in rupees

Give it a warehouse floor plan and the order pattern, and it finds the fewest robots that serve every order at a target busy level, then writes a one-page quote in rupees. It refuses to quote while any rupee value is still empty.

**Words used here.** AMR (autonomous mobile robot): a warehouse robot that drives itself. Tote: a plastic box of goods moved from a pick station to a dock. Gazebo: a 3D physics simulator, used only for the PC check. Capex: one-time spend on the robots. Payback: months until the saving equals the spend. More in [learn/overview.md](learn/overview.md) and [SPEC.md](SPEC.md).

## Install

Python 3.12 (3.13 also runs the tests). From this folder:

```bash
pip install -r requirements.txt
```

## Run

From this folder (`projects/p10-amr-quote`):

```bash
# 1. Refusal: the real decisions file has empty rupee values, so no quote is written (exit status 2)
PYTHONPATH=src python3 -m p10 quote examples/floor_small.json --decisions contracts/decisions.yaml --out out/

# 2. A full quote with example rupee values (writes out/report.json and out/quote.html)
PYTHONPATH=src python3 -m p10 quote examples/floor_small.json --decisions examples/decisions.demo.yaml --out out/

# 3. The floor as a Gazebo world, for the PC check (see PC_CHECKS.md, P10-C1)
PYTHONPATH=src python3 -m p10 world examples/floor_small.json --out out/floor_small.sdf
```

Exit status: 0 success, 1 a bad file or value (the message names the key), 2 refused because a rupee value is empty.

A decisions file whose name contains `demo` is treated as example inputs: the page says "EXAMPLE INPUTS, NOT A QUOTE" at the top.

For a real quote, copy `contracts/decisions.yaml` to a new file, fill the rupee values from a vendor quote and the buyer's wage figure, and run command 2 with that file. Do not put a guessed number in the real file.

The whole demo in order: `bash demo/run_demo.sh` (see [demo/demo_script.md](demo/demo_script.md)).

## Test

From the repo root:

```bash
python3 -m pytest projects/p10-amr-quote -q
```

All 79 tests run with nothing skipped (floor loader, simulator, cost model, Gazebo world writer, quote and command line).

## Where things are

- `contracts/`: shared types, the decisions file and the report schema (read only for the build cards).
- `src/p10/`: the code. `quote.py` builds and writes the report; `__main__.py` is the command line.
- `examples/`: a sample floor and the demo decisions (example rupee values, not sourced).
- `learn/`: the overview and one algorithm card per file.
- `PC_CHECKS.md`: checks that need the PC (Gazebo).
