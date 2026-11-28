# Demo script: AMR quote in rupees (3 minutes)

Run from `projects/p10-amr-quote` (or run `bash demo/run_demo.sh` from anywhere). Each shot says what is on screen and the command it runs. The rupee values in the demo are EXAMPLES, not sourced, and the screen says so.

| Time | Shot | Command | What appears on screen |
|---|---|---|---|
| 0:00 | 1. The floor | `cat examples/floor_small.json` | A 40 m by 25 m hall, 2 pick stations, 2 docks, 120 orders an hour, two 8-hour shifts a day. |
| 0:30 | 2. The refusal | `PYTHONPATH=src python3 -m p10 quote examples/floor_small.json --decisions contracts/decisions.yaml --out out/` | `refused: robot.capex_per_amr_inr is empty` and `refused: labour.operator_wage_inr_per_hour is empty`, then the prompt returns with status 2. The tool does not guess. |
| 1:00 | 3. The full quote | `PYTHONPATH=src python3 -m p10 quote examples/floor_small.json --decisions examples/decisions.demo.yaml --out out/` | The search table: one row per robot count with robots, throughput per hour, mean utilisation, unserved orders and meets target. Then `wrote out/report.json` and `wrote out/quote.html`. |
| 1:45 | 4. The page | Open `out/quote.html` in a browser | The banner "EXAMPLE INPUTS, NOT A QUOTE", the recommended robot count, throughput, utilisation, capex in ₹, labour saving in ₹ per year, running cost, payback in months, the assumptions list and the not-real-yet list on one page. |
| 2:30 | 5. Change one number | `sed 's/operator_wage_inr_per_hour: 250/operator_wage_inr_per_hour: 300/' examples/decisions.demo.yaml > out/decisions.demo-wage-300.yaml` then `PYTHONPATH=src python3 -m p10 quote examples/floor_small.json --decisions out/decisions.demo-wage-300.yaml --out out/wage-300/` | The search table is the same as shot 3 (the robot count does not depend on wage). The payback in `out/wage-300/quote.html` is shorter. |

Shot 4 is opened by hand; `demo/run_demo.sh` runs shots 1, 2, 3 and 5 in order and stops with an error if shot 2 does not exit with status 2.

Note for the recording: say on screen that the rupee values are example inputs. No figure in the demo is a market price.
