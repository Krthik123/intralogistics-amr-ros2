# PC checks for P10

Checks that need the PC (Gazebo or Docker). Everything else runs in a plain Python sandbox (SPEC.md, D1 to D6). Append a new heading for each card; do not edit earlier entries.

## P10-C1: Gazebo loads the generated world

Needs `gz` (Gazebo Harmonic, see https://gazebosim.org/docs/harmonic/install_ubuntu). Run from the repo root.

1. Generate the world from the example floor (the card's writer names the output path in the README):
   ```bash
   cd projects/p10-amr-quote && PYTHONPATH=src python3 -m p10 world examples/floor_small.json --out out/floor_small.sdf
   ```
2. Check it with Gazebo's parser:
   ```bash
   gz sdf -k projects/p10-amr-quote/out/floor_small.sdf
   ```
   Expected: `Valid`. A parser error shows the line number; note it, do not guess a fix.
3. Optional, with the desktop session: open it in the POC2 image (`projects/poc2-intralogistics-amr/Makefile`, target `sim`) with the file mounted. Expected: the aisles and stations match the floor file.

## P10-C3: the demo and the quote page on the PC

Needs the C1 and C2 modules on the branch (`src/p10/floor.py`, `world_sdf.py`, `fleet_sim.py`, `cost.py`) and an `examples/floor_small.json`. No ROS, Gazebo or Docker is needed for the quote; this check is a person reading the page on the PC. Run from the repo root.

1. Run the whole demo in order (shots 1, 2, 3 and 5; it stops if the refusal does not exit with status 2):
   ```bash
   cd projects/p10-amr-quote && bash demo/run_demo.sh
   ```
   Expected: the search table, then `wrote out/report.json` and `wrote out/quote.html`, then `demo done`.
2. Open the page in a browser (shot 4):
   ```bash
   xdg-open projects/p10-amr-quote/out/quote.html
   ```
   Expected: the banner "EXAMPLE INPUTS, NOT A QUOTE", the rupee figures with the ₹ sign and grouping like `₹75,00,000`, and the assumptions and not-real lists below the search table. Note any glyph that shows as a box; do not guess a font fix.

## P10-C1: world command for the files built in card P10-C1

The lead's entry above calls `python3 -m p10 world`, which is not in the card P10-C1 files (no `__main__.py` was in its list). This entry uses only `p10.floor` and `p10.world_sdf`, so it runs with the files that exist. Run from the repo root on the PC, with Gazebo Harmonic installed (see the install page in the lead's entry):

```bash
cd /home/user/robo- && mkdir -p projects/p10-amr-quote/out && PYTHONPATH=projects/p10-amr-quote/src python3 -c "from p10.floor import load_floor; from p10.world_sdf import graph_to_sdf; g, _ = load_floor('projects/p10-amr-quote/examples/floor_small.json'); open('projects/p10-amr-quote/out/floor_small.sdf', 'w', encoding='utf-8').write(graph_to_sdf(g)); print('wrote projects/p10-amr-quote/out/floor_small.sdf')" && gz sdf -k projects/p10-amr-quote/out/floor_small.sdf
```

Expected: `wrote projects/p10-amr-quote/out/floor_small.sdf`, then `gz sdf -k` prints `Valid`. If it prints a parser error, note the line number and the message in BUILD_REPORT.md; do not change the SDF element names without a new card. This command was not run in the cloud sandbox: `gz` is not installed there.

## Note (2026-11-29, POC2 copy): run the `cd` steps in a subshell

CodeRabbit (POC2 backlog Q12): P10-C1 step 1 and P10-C3 step 1 start with `cd projects/p10-amr-quote && ...`, and the next step repeats the `projects/p10-amr-quote/` path from the repo root. In one terminal the first `cd` stays in effect, so the next path is wrong. Earlier entries are not edited (rule above); run those steps in brackets instead, which keeps the terminal in the repo root:
```bash
(cd projects/p10-amr-quote && PYTHONPATH=src python3 -m p10 world examples/floor_small.json --out out/floor_small.sdf)
(cd projects/p10-amr-quote && bash demo/run_demo.sh)
```
