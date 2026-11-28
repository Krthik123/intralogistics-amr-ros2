# P10 build report

## P10-C2

Files built: `src/p10/fleet_sim.py`, `src/p10/cost.py`, `tests/test_fleet_sim.py`, `tests/test_cost.py`, and four algorithm cards in `learn/algorithms/`. No `src/p10/__init__.py` was created (C1 owns it). Nothing was edited in `contracts/` or in POC2.

Import note for C1 and C3: the modules import `p10_types` from `contracts/`, so run them with `PYTHONPATH=src:contracts` (not `PYTHONPATH=src` alone as SPEC D2 shows). The tests add both paths themselves.

Scope taken from the card: the simulator is pure Python with no traffic, collisions or charging. Two choices the card left open, both recorded in the docstrings:
- Each robot starts at the first dock; a trip is drive to pick, then to dock, plus two stops. Availability divides the trip time.
- Orders released after the counted end (sim hours minus the worst single-task time) are not counted, so the last orders are not called unserved just because the clock stopped.

Check command (card): `python3 -m pytest projects/p10-amr-quote/tests/test_fleet_sim.py projects/p10-amr-quote/tests/test_cost.py -q`

Output:
```
..............                                                           [100%]
14 passed in 0.07s
```

Search on the hand-built two-station floor (test prints it with `-s`):
```
P10-C2 search reason: 3 robots is the fewest that serves every order at 77% utilisation, at or under the 80% target; 2 robots left 132 order(s) unserved at 100% utilisation
  robots=1 throughput/h=50.8 util=1.00 unserved=575 meets=False
  robots=2 throughput/h=110.0 util=1.00 unserved=132 meets=False
  robots=3 throughput/h=127.7 util=0.77 unserved=0 meets=True
```

Other checks run after the merge into this branch:
```
$ python3 -m pytest projects/p10-amr-quote -q
........................                                                 [100%]
24 passed in 0.13s

$ python3 projects/poc-shared/tools/check_learning_coverage.py
learning coverage OK: 92 file(s) checked, each with a complete card
```

PC checks: none for C2. The card needs no ROS, Gazebo or Docker, so `PC_CHECKS.md` is unchanged.

Not checked: `random.expovariate` could not be confirmed against the Python docs (the search returned only heapq pages); `heapq` was checked against its docs summary. The rupee values in the tests are test inputs, not market figures.

## P10-C3: quote, command-line tool, README and demo

Status: **partly done.** The quote module, the command line, the tests that need no other card, the README, the demo script and the algorithm cards are written. The full quote run (check D3, D4, D6 and the demo) is blocked: the C1 modules (`p10.floor`, `p10.world_sdf`) are not on `build/p10-amr-quote` yet. C2 is merged. No stand-in was written for them.

Names C3 imports and their status on this branch (after merging C2 at `5a4ef1b`):
- `fleet_sim.search(graph, site, decisions)`: present (C2), signature matches
- `cost.cost_for(robots, site, decisions)`: present (C2), signature matches
- `floor.load_floor`: missing (C1)
- `world_sdf.graph_to_sdf`: missing (C1)

Imports of these happen inside the functions in `src/p10/__main__.py`, so the refusal path runs without them. Four tests that need C1 are skipped with the reason printed.

### Check output: `python3 -m pytest projects/p10-amr-quote -q`

```
.....ssss.........................................                       [100%]
46 passed, 4 skipped in 0.54s
```

The 4 skips are the full-run CLI tests in `tests/test_cli.py`, which need the C1 modules (`p10.floor`, `p10.world_sdf`) and `examples/floor_small.json`. The 46 passed include C2's tests.

### Check output: refusal with empty rupee values (card check, D2)

Command, from `projects/p10-amr-quote`: `PYTHONPATH=src python3 -m p10 quote examples/floor_small.json --decisions contracts/decisions.yaml --out out/`

```
refused: robot.capex_per_amr_inr is empty
refused: labour.operator_wage_inr_per_hour is empty
no quote written: fill the rupee values from a vendor quote or the buyer (decisions.yaml)
exit=2
```

### Check output: full quote with demo decisions (blocked, D3)

Command: `PYTHONPATH=src python3 -m p10 quote examples/floor_small.json --decisions examples/decisions.demo.yaml --out out/`

```
ModuleNotFoundError: No module named 'p10.floor'
exit=1
```

### Check output: report schema (D4, blocked)

```
FileNotFoundError: [Errno 2] No such file or directory: 'out/report.json'
```

The schema itself is checked by `tests/test_quote.py` on a hand-built report, which passes (in the pytest run above).

### Check output: learning coverage (D5)

Command: `python3 projects/poc-shared/tools/check_learning_coverage.py`

```
learning coverage OK: 92 file(s) checked, each with a complete card
```

### Harness check

Command: `python3 .harness/harness.py check --full`

```
harness check: 0 new, 0 known, 1321 files
```

### Not done, and why

- D3, D4, D6 and the demo run need C1 on the branch (`floor.load_floor`, `world_sdf.graph_to_sdf`). Once C1 merges, run `python3 -m pytest projects/p10-amr-quote -q` again: the 4 skipped tests then run.
- `PROJECT-MAP.md` has no rows for `projects/p10-amr-quote/` yet. That file is not owned by this card, so the lead should add rows for the new files: `src/p10/quote.py`, `src/p10/__main__.py`, `tests/test_quote.py`, `tests/test_cli.py`, `README.md`, `demo/demo_script.md`, `demo/run_demo.sh`, the four cards in `learn/algorithms/`.
- `src/p10/__init__.py` is owned by C1 and was not created. `quote.py` puts `contracts/` on the import path itself, so it does not need that file.
- Floor errors: the CLI catches `ValueError` and `OSError` from `load_floor`. C1 should raise a `ValueError` subclass for a bad floor file, or this path must be widened.
- Gazebo check: see `PC_CHECKS.md`, section P10-C3.

Each build card appends its own section. Sections are never edited by another card.

## P10-C1: floor description to graph and Gazebo world

### What was built

- `src/p10/floor.py`: reads the floor JSON and checks every value. Refuses with a message that names the key or id (missing key, station outside the floor, aisle of zero length, duplicate or bad id, shelf outside the floor, no pick station or no dock). Builds the `FloorGraph` and `SiteProfile` from `contracts/p10_types.py`. Every aisle becomes two one-way edges. Aisle ends and aisle crossings are shared nodes. A station on an aisle is joined along the aisle. A station off every aisle is joined to the nearest aisle node.
- `src/p10/world_sdf.py`: writes the graph as one SDF 1.9 XML world: a floor plane, one box per shelf, the aisles as thin flat boxes (each two-way link drawn once), one cylinder marker per station named `pick_<id>`, `dock_<id>` or `charger_<id>`.
- `src/p10/__init__.py`: empty package marker (docstring only).
- `examples/floor_small.json`: the demo hall, 40 m by 25 m. Result on load: 15 nodes, 36 one-way edges, 4 shelves, 120 orders an hour, 2 shifts of 8 h, 300 working days.
- `tests/test_floor.py` (16 tests) and `tests/test_world_sdf.py` (7 tests).
- Algorithm cards for all six owned files, in `learn/algorithms/`.
- `PC_CHECKS.md`: a P10-C1 entry appended (the Gazebo command). The lead's earlier entry was left unchanged.

### Check output (card check, run from the repo root)

```
$ python3 -m pytest projects/p10-amr-quote/tests/test_floor.py projects/p10-amr-quote/tests/test_world_sdf.py -q
.......................                                                  [100%]
23 passed in 0.08s
```

### Other checks run

```
$ python3 -m pytest projects/p10-amr-quote -q
.................................                                        [100%]
33 passed in 0.13s

$ python3 projects/poc-shared/tools/check_learning_coverage.py
learning coverage OK: 94 file(s) checked, each with a complete card

$ python3 .harness/harness.py check --full
harness check: 0 new, 0 known, 1321 files
```

The 33 product tests are the 23 above plus the 10 contract tests from the lead's card.

### Not checked, and why

- Gazebo (`gz sdf -k`) was not run: `gz` is not installed in the cloud sandbox. The exact command is in `PC_CHECKS.md` under P10-C1. Until it prints `Valid`, the SDF element names are unconfirmed against Gazebo.
- The SDFormat 1.9 spec pages could not be read in this session (the fetched URLs returned the 1.12 page, and the GitHub sdf9 paths returned 404). The element names come from the format as known to the builder. The PC check is the test that decides.
- The lead's `PC_CHECKS.md` entry calls `python3 -m p10 world`. No `__main__.py` is in card P10-C1's file list, so that command does not exist yet. The P10-C1 entry appended to `PC_CHECKS.md` runs the same job with the files that do exist.

### Choices the card left open (for the lead to check)

- A shelf's `at` is its south-west corner, not its centre. The floor format text does not say which.
- A station off every aisle is joined to the nearest aisle node by a straight spur, not to the nearest point of an aisle. The robot drives to the node and back.
- Aisle crossings that are not at an aisle end also become nodes, so the graph stays connected at them.
- The drawing sizes in `world_sdf.py` (aisle width 1.2 m, shelf height 1.5 m, marker radius 0.4 m) are drawing defaults, not site measurements.
- `floor.py` and `world_sdf.py` find `contracts/` from their own location and add it to the import path, because `contracts` is not a package. This keeps the tests and the later CLI on the same import rule.

### Notes

- The repo's root CLAUDE.md asks that every new file get a row in `PROJECT-MAP.md` in the same change. Card P10-C1 limits this card to its owned files, so `PROJECT-MAP.md` was not edited. The lead should add the rows for the new files.
- A security hook warned about the standard XML parser. The writer only builds XML with `xml.etree.ElementTree` and the tests parse only that generated text, so no outside input is parsed. The warning was not acted on.

### Post-merge re-run (on build/p10-amr-quote after the merge, same commands)

```
$ python3 -m pytest projects/p10-amr-quote/tests/test_floor.py projects/p10-amr-quote/tests/test_world_sdf.py -q
.......................                                                  [100%]
23 passed in 0.09s

$ python3 -m pytest projects/p10-amr-quote -q
........................................................................ [ 98%]
.                                                                        [100%]
73 passed in 1.12s

$ python3 projects/poc-shared/tools/check_learning_coverage.py
learning coverage OK: 102 file(s) checked, each with a complete card
```

Push note: `cloud/P10-C1` was rebased onto the build branch after its first push, so a plain push of `cloud/P10-C1` was rejected as non-fast-forward. Nothing was force-pushed. The card's commits are in `build/p10-amr-quote` through the merge `fb8efbd`; the remote `cloud/P10-C1` still holds the pre-rebase commit `b3774c6`.

## Integration

Run on `build/p10-amr-quote` on 2026-11-05, in the cloud sandbox (Python 3.13, no ROS, no Gazebo, no Docker, no GPU). The three cards are joined: no import, name, path or error-type mismatch was found, so no source file in `src/p10/`, `contracts/` or `tests/` was changed. Every SPEC check that needs no PC passes.

### SPEC done checks

| # | Check (as written in SPEC.md) | Exact output | Result |
|---|---|---|---|
| D1 | `python3 -m pytest projects/p10-amr-quote -q` | `73 passed in 1.34s` (no skips, no failures) | PASS |
| D2 | `PYTHONPATH=src python3 -m p10 quote examples/floor_small.json --decisions contracts/decisions.yaml --out out/` from `projects/p10-amr-quote` | `refused: robot.capex_per_amr_inr is empty` / `refused: labour.operator_wage_inr_per_hour is empty` / `no quote written: fill the rupee values from a vendor quote or the buyer (decisions.yaml)` / `exit=2` | PASS |
| D3 | `PYTHONPATH=src python3 -m p10 quote examples/floor_small.json --decisions examples/decisions.demo.yaml --out out/` | search table (below), then `wrote out/report.json` and `wrote out/quote.html`, `exit=0` | PASS |
| D4 | the `jsonschema` one-liner from SPEC, from `projects/p10-amr-quote` | `valid` | PASS |
| D5 | `python3 projects/poc-shared/tools/check_learning_coverage.py` | `learning coverage OK: 102 file(s) checked, each with a complete card` | PASS (after the fix below) |
| D6 | the same `--seed 1` run twice into `out/d6a/` and `out/d6b/`, then `diff` | no output, `diff exit=0` | PASS |
| D7 | `gz sdf -k projects/p10-amr-quote/out/floor_small.sdf` | `gz` is not installed here, so not run. The world file is written (`wrote out/floor_small.sdf`, exit 0) and is well-formed XML (`xml.etree.ElementTree` parses it). | NOT RUN: needs the PC |

The search table from D3 (the same in the demo):
```
robots  throughput/h  utilisation  unserved  meets target
     1          30.7       100.0%       724  no
     2          68.7       100.0%       440  no
     3         106.9       100.0%       155  no
     4         127.6        89.0%         0  no
     5         127.6        71.2%         0  yes
```
Recommended fleet: 5 robots (the fewest that serve every order at or under the 80% target).

### Demo run

`bash projects/p10-amr-quote/demo/run_demo.sh` ran shots 1, 2, 3 and 5 and exited with `demo done` and `exit=0`. The refusal in shot 2 exited with status 2, as the script requires. Shot 4 (open the page in a browser) was not run here.

Produced files (generated, git-ignored, so they exist only in this sandbox and are not pushed):
- `projects/p10-amr-quote/out/report.json` and `projects/p10-amr-quote/out/quote.html` (demo values)
- `projects/p10-amr-quote/out/wage-300/report.json` and `projects/p10-amr-quote/out/wage-300/quote.html` (shot 5: the operator wage raised from 250 to 300 in the demo values)
- `projects/p10-amr-quote/out/floor_small.sdf` (the Gazebo world, for D7)

Shot 5 check, `diff out/report.json out/wage-300/report.json`: payback moves from 40.76 to 32.50 months and net saving from ₹36,80,000 to ₹46,16,000 a year. Recommended robots (5), throughput and utilisation do not change, as the demo script says. Rupee check by hand for the demo values: 120 orders/h × 8 h × 2 shifts × 300 days = 5,76,000 tote moves a year; × 90 s = 14,400 hours; × ₹250 × 1.3 = ₹46,80,000 labour saving; capex 5 × ₹25,00,000 = ₹1,25,00,000; running 8% of capex = ₹10,00,000 a year; payback 1,25,00,000 ÷ 36,80,000 × 12 = 40.76 months. All rupee figures in the report come from `decisions.yaml` or the demo file, which is marked EXAMPLE VALUE. No rupee figure is in the code.

### Changes made in this integration

- `projects/poc-shared/tools/check_learning_coverage.py`: added `out` to `SKIP_DIRS`. The demo writes generated output into `projects/p10-amr-quote/out/`, and the checker then failed on 5 files that have no card. `out` is output, not source, like the `results` folder the checker already skips. No other POC has an `out` folder with source in it. Its card (`projects/poc-shared/learn/algorithms/tools__check_learning_coverage.py.md`) was updated to say so.
- `.gitignore`: `projects/p10-amr-quote/out/` added (generated demo output is not committed).
- `PROJECT-MAP.md`: 49 rows added for every file of `projects/p10-amr-quote/` and `cards/P10-C1.md` to `P10-C3.md`, dated 2026-11-05. `python3 .harness/harness.py check --full` after the rows: `harness check: 0 new, 0 known, 1332 files`.
- `projects/p10-amr-quote/README.md`: the test paragraph said four tests were skipped. All 73 now run, so the paragraph was corrected.

### Still needs the PC

- D7: install Gazebo Harmonic, then run `gz sdf -k projects/p10-amr-quote/out/floor_small.sdf` from the repo root. Expected `Valid`. If there is a parser error, note the line number here; do not change the SDF element names without a new card. This is the only SPEC check not run.
- Demo shot 4: open `projects/p10-amr-quote/out/quote.html` in a browser. Check the "EXAMPLE INPUTS, NOT A QUOTE" banner, the `₹` signs and the Indian digit grouping (for example `₹46,80,000`), and that no glyph shows as a box (`PC_CHECKS.md`, P10-C3).
- The optional POC2 check in `PC_CHECKS.md` (P10-C1, step 3), if the aisles in Gazebo should be compared with the floor file by eye.

### Not checked, and why

- The rupee values in `examples/decisions.demo.yaml` are example numbers, not sourced prices or wages. The quote says so on its page. A real quote needs a vendor quote and the buyer's wage.
- The speed, load time, availability, overhead and human-seconds values are coder defaults, marked as such in `contracts/decisions.yaml`. They are not measured.
- The simulator has no traffic, collisions or charging (SPEC section 8). The throughput is an estimate.
