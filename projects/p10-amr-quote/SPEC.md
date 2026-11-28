# P10: AMR quote in rupees

Product 10 of the 15 in `docs/proposals/fifteen-projects-50-days-2026-11-02.md` (row 10). Status: **spec and contracts only. No product code is built yet. The three build cards in `cards/` are the next step.**

## Words used here

- **AMR (autonomous mobile robot)**: a warehouse robot that drives itself and carries a tote (a plastic box of goods) from one place to another.
- **Tote move (task)**: one trip of one tote from a pick station to a dock. This product counts one order as one tote move. That is a simplification (see "not real yet").
- **Fleet simulator**: a program that plays many robots doing tote moves on the floor, in simulated time, and reports how many moves finish per hour and how busy the robots are. It runs in pure Python, not in Gazebo.
- **Gazebo**: a physics simulator that draws the floor and the robots in 3D. Here it only shows the floor the buyer described; it is the PC check, not the sales number.
- **Payback**: months until the money saved by the robots equals the money spent on them.
- **Capex**: one-time spend (the robots). **Running cost**: spend each year to keep them working.

## 1. The daily user

An **AMR sales engineer** at an integrator or AMR vendor in India (or a warehouse operations manager who wants a number before a vendor call). They have a floor plan or a rough sketch, the order volume and the shift pattern, and they need one page they can send to a buyer that says how many robots, what they do, and what they save in rupees.

## 2. The problem

Vendors quote robots by the robot, not by the warehouse. A buyer asks "how many do I need and when do I get my money back?" and today the answer comes from a slide deck or a guess. This tool gives an answer built from the buyer's own floor and orders, with every rupee input typed in by a person and written in the report.

## 3. The demo (3-minute screen recording)

Shown from the terminal and one browser tab. Commands are in `demo/demo_script.md` (built by C3).

1. (0:00) Show `examples/floor_small.json`: a 40 m by 25 m hall, 2 pick stations, 2 docks, 120 orders an hour, two 8-hour shifts a day.
2. (0:30) Show `contracts/decisions.yaml`: the rupee lines are empty (null) for the real quote. Show the refusal: `python3 -m p10 quote examples/floor_small.json --decisions contracts/decisions.yaml` prints `refused: robot.capex_per_amr_inr is empty` and exits with status 2. The tool does not guess.
3. (1:00) Run the demo with example rupee inputs: `python3 -m p10 quote examples/floor_small.json --decisions examples/decisions.demo.yaml --out out/`. The search table prints one row per robot count: robots, throughput per hour, mean utilisation, unserved orders, meets target.
4. (1:45) Open `out/quote.html`: the recommended robot count, throughput, utilisation, capex in ₹, labour saving in ₹ per year, running cost, payback in months, the assumptions list, and the "not real yet" list on the same page.
5. (2:30) Change one number (for example `operator_wage_inr_per_hour`) in the demo decisions file, run again, and show the payback move. The order count and robot count do not change, because they do not depend on wage.

The demo says on screen, in plain words, that the rupee values are example inputs.

## 4. What "done" means (each check is a command, and its output proves it)

| # | Check (run from the repo root) | Proves | Expected output |
|---|---|---|---|
| D1 | `python3 -m pytest projects/p10-amr-quote -q` | Contracts, floor graph, simulator, cost model, quote and CLI pass their tests | ends with `passed` and no `failed` |
| D2 | `PYTHONPATH=src python3 -m p10 quote examples/floor_small.json --decisions contracts/decisions.yaml --out out/` (run from `projects/p10-amr-quote/`) | Empty rupee inputs refuse the quote | `refused:` line naming `robot.capex_per_amr_inr`, exit status 2 |
| D3 | `PYTHONPATH=src python3 -m p10 quote examples/floor_small.json --decisions examples/decisions.demo.yaml --out out/` (run from `projects/p10-amr-quote/`) | A full quote is written | `wrote out/report.json` and `wrote out/quote.html` |
| D4 | `python3 -c "import json,jsonschema; jsonschema.Draft202012Validator(json.load(open('contracts/report.schema.json'))).validate(json.load(open('out/report.json'))); print('valid')"` (from `projects/p10-amr-quote`) | The report matches its contract | `valid` |
| D5 | `python3 projects/poc-shared/tools/check_learning_coverage.py` (from the repo root) | Every source, config and test file has an algorithm card | `learning coverage OK` |
| D6 | From `projects/p10-amr-quote/`: the D3 command with `--seed 1` twice, once with `--out out/d6a/` and once with `--out out/d6b/`, then `diff out/d6a/report.json out/d6b/report.json` (one `out/` would overwrite the first report) | The same inputs give the same report | `diff` prints nothing |
| D7 | PC check, see `PC_CHECKS.md` (Gazebo loads the generated world) | The generated world is a valid Gazebo file | `gz sdf -k` prints `Valid` |

D1 to D6 run in a plain Python sandbox with no ROS, Docker or GPU. D7 needs the PC.

## 5. How the parts fit

See `learn/overview.md` for the one diagram. Short version: the floor file goes to the floor-graph builder (C1), the graph goes to the fleet simulator (C2) and the cost model, and the results go to the report writer and the HTML page (C3). Shared types and file formats live in `contracts/` (lead).

## 6. Open-source bases and what each one is used for

Each line is one sentence quoted from the official docs page, with the URL. Mark **untested** means the quote came through a summary tool and was not read in full by a person.

| Base | What it is used for here | Quote from the official docs | URL | Status |
|---|---|---|---|---|
| Nav2 (ROS 2 navigation) | Not used in the cloud core. The POC2 stack (Nav2 inside) is the PC check that the sim drives the same way the fleet sim assumes. | "An open-source, production-grade autonomy framework trusted by 300+ companies worldwide." | https://docs.nav2.org/rolling/ | untested: quote from a summary read, and it says 300+ where the proposal's checked page says 100+. Do not use a company count in sales text until someone reads the page. |
| Gazebo Harmonic | Draws the generated floor for the PC check (D7). | "This is documentation for Gazebo Harmonic, an older but still supported version of Gazebo." | https://gazebosim.org/docs/harmonic/install_ubuntu | untested: quote from a summary read; the install page, not a feature page. |
| pytest | Runs every test in D1. | "The pytest framework makes it easy to write small, readable tests, and can scale to support complex functional testing for applications and libraries." | https://docs.pytest.org/en/stable/ | read via summary, untested in full |
| PyYAML | Reads `decisions.yaml` (`contracts/p10_types.py:load_decisions`). | "PyYAML is a YAML parser and emitter for Python." | https://pyyaml.org/wiki/PyYAMLDocumentation | read via summary, untested in full |
| jsonschema | Checks `report.json` against `contracts/report.schema.json` (D4, `tests/test_contracts.py`). | "jsonschema is an implementation of the JSON Schema specification for Python." | https://python-jsonschema.readthedocs.io/en/stable/ | read via summary, untested in full |

The product's own code is plain Python 3.12 (standard library plus PyYAML and jsonschema). Nothing is built from scratch that an open-source base already does, except the fleet simulator and the cost model, which are small and specific to this product. Those two are the product's own layer.

## 7. Rupee inputs (decisions.yaml)

Every rupee value is `null` in `contracts/decisions.yaml` until a vendor quote or a buyer gives it. The quote refuses to run while one is `null`. No rupee figure is invented in the code. The demo file `examples/decisions.demo.yaml` has example rupee values, labelled as examples in the file and on the HTML page. The non-rupee values (speed, wait times, peak factor, seed) have coder defaults, each marked as such.

## 8. What is not real yet

- **No ROS, Gazebo or robot runs in the core.** The simulator is a simple discrete-event model in Python. It does not model traffic jams, aisle crossings, collisions or charging. Its throughput is an estimate and is marked so.
- **One order equals one tote move** from a pick station to a dock. Real orders can have many lines, and totes can go to shelves. Not modelled.
- **No real site, vendor or price.** Every rupee number is typed by a person. The example numbers are not sourced and are not market prices.
- **Labour saving uses a simple rule**: tote moves per year times the time a person needs per move, times the wage with overhead. It ignores breaks, absence, training and the people who stay for other work.
- **Payback is a simple division** (capex divided by net saving per month). It ignores interest, depreciation, tax, price drops, and the ramp-up of a new site.
- **The Gazebo world is a box floor with the aisles and stations.** It is drawn from the floor file. Shelves are boxes, not racking. No safety certification (ISO 3691-4 is not checked) and the tool must not be used near people.
- **No PDF.** The quote is HTML and JSON. A PDF needs a converter that is not chosen yet.
- **No Indian wage data is built in.** The wage is an input from the buyer.
- **Not checked against the proposal's sales evidence.** Warehousing growth (Knight Frank, Second-hand) is not used in any number here.
- **The `p10` command-line tool, the simulator and the cost model are not written yet.** They are the three build cards.
