# Night report, Flow 2 (2026-11-29)

Branch `build/poc2-flow2` (worktree `Robo/.claude/worktrees/poc2-flow2`). Nothing pushed or merged. Opus wrote and reviewed everything directly (no worker), as the brief approved.

## Final state at the end of the night (backlog Q22, about 06:20 IST)

Read this block first; the rounds below are the history. Rounds 1-5 are jobs 1-16 of the first briefs; the backlog jobs Q1-Q21 that followed are logged in `poc-study/poc2/night-2026-11-29/flow2-backlog.md`.

| | Result |
|---|---|
| Commits on `build/poc2-flow2` since Flow 1's `f0da486` | 96 including this report commit (local, nothing pushed or merged) |
| PC Python, POC2 (`amr_mission/test`, `amr_tests/test_nav_config.py`, `tests/`) | **179 passed, 2 failed**: both in `test_radish_to_bag.py`, which needs `rosbags` (not installed) |
| PC Python, `poc-shared` schema + contracts + join tests | **38 passed, 2 skipped, 1 failed**: `test_coverage_passes_on_repo` fails only because a local colcon run at 04:26 left root-owned, git-ignored `ros2_ws/build`, `install`, `log` folders that the card checker scans. Not removed (no rm tonight); removing them makes it pass |
| `test_dashboard.py`, `test_broker_roundtrip.py` | cannot load: no `fastapi`, no `paho` on the PC |
| Colcon in the image, CI job | 54 tests, 0 failures, 1 skipped (round 5; not rerun after Q12-Q21, which added no colcon tests) |
| Bugs fixed | 3 Docker-only bugs (round 1), 5 from the bug hunt (Q6), CodeRabbit 36 findings: 29 fixed, 3 written down, 4 false alarms |
| Harness | `check --full`: 0 new |

**Live vs test-only.** Live on the PC (earlier, Flow 1): the simulator, SLAM map (gate P2-2) and the localization frame tree. Everything Flow 2 added tonight is **test-only, never driven**: Nav2 with zones and docking, the five-mission run, the dashboard → MQTT → bridge → mission chain (passes with an in-memory fake broker against the official VDA 5050 3.0.0 schemas), `make demo` and the video script (dry-run tested), the factory world draft, the joined quote (33 of 39 inputs assumed).

**Open yeses: 7 (the pause fix, item 2, was done as backlog job Q26), on one page with a sentence to type for each: `learn/MORNING-DECISIONS.md`** (docking option A on branch `build/poc2-docking-optiona`, merge into `build/poc-24h`, image rebuild + dashboard venv + PC test libraries + preflight A1-A3, Intel log download, buyer-brief questions). The open questions in the rounds below are superseded by that sheet where they overlap.

## Summary (rounds 1-5, written during the night)

- **What changed:** (B) every POC2 file now maps to a card: 5 new cards, 3 stale cards fixed, `learn/COVERAGE.md`. (C) 3 real bugs fixed, each with a test: the mission tests never ran under colcon, and inside Docker the zone helper and the mission node could not find `decisions.yaml`. Added a README draft for shipping. (D) a humanoid desk research file answering all 5 items with official quotes.
- **How verified:** the card checker `check_learning_coverage.py` reports OK on 88 files. Harness `check --full`: 0 new. Inside the ROS image, colcon tests went from **4 failed + 1 package with 0 tests** to **35 tests, 0 failures, 1 skipped**. PC Python: 78 passed before, 80 after (2 new tests). The new tests fail on the old code (checked). CodeRabbit reviewed the changes and found 3 real issues; all 3 are fixed.
- **Round 3 (jobs 6-10):** broker host override, isolation for every make target, 7 break-it lab sheets (written, not run), a factory world draft that keeps the saved map valid, and 4 quote inputs sourced. The headline: at India's legal minimum wage the 2-robot quote pays back in 247 months, not 53. Details and open questions 10-14 are in the last section.
- **Round 4 (jobs 11-12):** the docking server now starts with Nav2 (`use_docking`, on by default), so the mission no longer hangs at the dock step (worked out and tested without a simulator; not yet driven). The business case reruns the quote on 54 scenarios. Its answer: at the legal minimum wage the robot never pays back within 36 months, even with 3 shifts, 7 days and a 40 % cheaper robot (best 42 months). Only at the official upper-bound pay with all three does it pay back: 29-35 months. Details and open questions 15-19 are in the last section.
- **Round 5 (jobs 13-16):** merging this branch into Flow 1's `build/poc-24h` was rehearsed in a throwaway copy: 0 conflicts and all no-sim tests pass on the result. The full CI colcon job passed in the image (54 tests, 0 failures, 1 skipped). `learn/FLOW1-ADOPT.md` tells Flow 1 what to take, step by step. For step 8, keep the Intel Research Lab log (16.4 MB, CC BY, has odometry, converter ready); download waits for your yes. Open questions 20-22 are in the last section.
- **What's left:** 4 PC-Python test files cannot run without packages that are not installed (rosbags, paho-mqtt, fastapi, amqtt), and installs were not allowed tonight. The Docker image lacks paho-mqtt (it needs pip 2.x; apt's 1.6.1 is too old, found in Q18), which blocks step 6. The open questions are at the end; the current list is `learn/MORNING-DECISIONS.md`.

## B. Card coverage

| Before | After |
|---|---|
| 1 logic file with no card (`tools/map_drive.py`) | full card + diagram |
| `config/slam.yaml`, `maps/warehouse.yaml` with no card (the card checker failed on both) | full cards + diagrams |
| `slam.launch.py` card stale: missed the EKF the launch now starts, and the `slam.yaml` file | rewritten steps, inputs, what breaks, diagram |
| `model.sdf` card stale: missed the frictionless caster and the `gpu_lidar` type | updated (reasons taken from commits 84d33dc and 7911b37) |
| Build markers, `.pgm` maps, test CMakeLists, docs: no card | one shared card, `learn/algorithms/setup-files.md` |
| No coverage table | `learn/COVERAGE.md`: all tracked files mapped (100%), 33 logic + rest setup |

CodeRabbit caught one error in my new `slam.yaml` card: I had written that a 0.5 rad turn adds a new scan. The slam_toolbox Jazzy source (`src/slam_toolbox_common.cpp`, `shouldProcessScan`) shows that with `check_min_dist_and_heading_precisely: false` only distance (about 0.45 m) and time (0.5 s) count. Fixed.

## C. Tests: before and after

Tests that need no simulator. "Docker" means a throwaway container from the existing `robo-poc2-amr:jazzy` image, started with `docker run --rm --network none`. I did not use `docker compose`, because the shared compose project name `robo-poc` belongs to Flow 1's running broker; compose could have recreated that broker. Flow 1's containers were not touched.

| Test | Where | Before | After |
|---|---|---|---|
| `amr_mission` (mission state machine) | Docker colcon | **package failed: 0 tests found** (exit 5) | 23 tests, 0 failures, 1 skipped |
| `amr_tests/test_nav_config.py` | Docker colcon | **3 failed** (decisions.yaml not found) | 11 passed |
| `amr_bringup`, `amr_vda5050` | Docker colcon | 0 tests in each (none written for colcon) | same |
| `test_mission_logic.py` | PC Python | 22 passed | 23 passed |
| `test_nav_config.py` | PC Python | 10 passed | 11 passed |
| `poc-shared/tests/test_vda5050_schema.py` (VDA 5050 messages vs official 3.0.0 schemas) | PC Python | 20 passed | 20 passed |
| `poc-shared/tests/test_contracts.py` | PC Python | 9 passed | 9 passed |
| `poc-shared/tests/test_join_e2e.py` | PC Python | 10 passed, 2 skipped (no mujoco, no amqtt) | same |
| `poc-shared/tests/test_broker_roundtrip.py` (MQTT link) | PC Python | cannot load: no `paho` | same; not run |
| `poc-shared/tests/test_dashboard.py` | PC Python | cannot load: no `fastapi` | same; not run |
| `tests/test_radish_to_bag.py` | PC Python | 7 passed, 2 failed: no `rosbags` | same |
| `make check` (static checks) | PC | OK | OK |

Not run: `amr_tests/test_navigation.py` (needs the simulator; that is Flow 1's gate P2-3).

### What was fixed (one commit each)

1. **`amr_mission/setup.py` did not name pytest.** Without it colcon falls back to unittest, finds 0 tests and fails the package. CI would hit the same failure. Fix: `tests_require=["pytest"]` and `<test_depend>python3-pytest</test_depend>`, the same as `amr_vda5050`.
2. **`zone_geometry.py` read `POC_DECISIONS_FILE`, but docker-compose sets `POC_DECISIONS`.** The compose file also mounts only `ros2_ws`, so the upward search fails too. Inside the container, `nav.launch.py` (Collision Monitor zones) and 3 tests stopped with "cannot find decisions.yaml". Fix: read `POC_DECISIONS_FILE`, then `POC_DECISIONS`. New test `test_decisions_file_comes_from_poc_decisions_inside_docker`.
3. **`mission_logic.find_decisions_file` read no environment variable at all.** Inside the container, the mission node would stop unless `decisions_file` was passed by hand. Fix: with no start folder, `POC_DECISIONS` wins. New test `test_poc_decisions_variable_wins_when_no_folder_is_given`. The test file used to crash on `HERE.parents[5]` in the container. It now falls back to `POC_DECISIONS`, and the one upward-search test is skipped there with a stated reason (it still runs and passes on the PC). No assertion was loosened.
4. Fact fix: the `amr_vda5050/package.xml` comment called the rosdep key unverified. `rosdep resolve python3-paho-mqtt` in the image gives `apt python3-paho-mqtt`.

### Found for step 6 (the dashboard order drives the robot), not fixed

- The Docker image has no `paho-mqtt`, so `ros2 run amr_vda5050 vda_bridge` fails at import inside the container. The fix is to add `python3-paho-mqtt` to the apt list in `docker/Dockerfile` and rebuild. I did not do it: it is an install and a rebuild, so it needs your OK.
- Nothing publishes `/battery_state`. The bridge copes with that: it reports the warning `batteryUnknown`.

### README draft

`README-ship-draft.md` (a proposal, not applied, so it cannot conflict with Flow 1's README edits). It has a proposed `make demo` (one start command, with the test it needs first), a table of how to run each of the 7 demos with its real status, and additions to "What is not real yet". The Makefile is unchanged.

## D. Humanoid desk research

File: `poc-study/humanoid-intralogistics/research-open-items-2026-11-29.md` (repo root of this worktree). Every claim is quoted from an official page read tonight; one Unreal API default is marked second-hand.

| Question | Answer |
|---|---|
| IK for TIAGo++ arms | **mink** (Apache-2.0, built on MuJoCo, has mobile-base + arm and two-arm examples); fallback MuJoCo `minimize.least_squares` |
| Conveyor | static box geom with **`surfacevel`** (MuJoCo 3.11.0+); no joints |
| MuJoCo to USD | `mujoco.usd.exporter.USDExporter`; writes upAxis Z, a fixed 60 time codes/s, and **no metersPerUnit**, so other tools read metres as centimetres. Fix: set metersPerUnit 1.0 after export |
| UE 5.7 | USD Stage Actor, then the generated Level Sequence plays it. Lumen and HW ray tracing need DX12 + SM6 + "AMD RX-6000 series or newer" |
| LeRobot 0.7.0 | `pip install 'lerobot[training]'` (+`smolvla`); ACT and SmolVLA `lerobot-train` lines quoted; **no ROCm notes in its docs**; PyTorch-ROCm uses device `cuda` |

Extra open questions from D (install routes for LeRobot and `mujoco[usd]`, and whether UE 5.7 is on Windows) are at the end of that file.

## Open questions for Karthik

1. Shall I add `python3-paho-mqtt` to `docker/Dockerfile` and rebuild the image (about 20-30 min)? It is needed for step 6.
2. Shall the PC get a Python environment with the test pins (`projects/poc-shared/dashboard/requirements-test.txt`, plus `rosbags==0.11.9`), so the dashboard, MQTT round-trip and real-log tests can run? This is an install.
3. Shall I merge `build/poc2-flow2` into `build/poc-24h` after Flow 1 finishes? The fixes touch `zone_geometry.py`, `mission_logic.py` and the mission test, which Flow 1 may also edit tonight.
4. Shall `README-ship-draft.md` be folded into `README.md` now, or at step 9?

## Round 2 (jobs 3, 4, 5), 2026-11-29

No simulator and no ROS node was started. Docker ran only throwaway `colcon test` containers (`--network none`, `ROS_DOMAIN_ID=77`, `GZ_PARTITION=flow2`) and one `rm` of my own build output. The image `robo-poc2-amr:jazzy` was not rebuilt or retagged. Nothing was pushed.

### What changed

| Job | Result | Commits |
|---|---|---|
| 3. Factory quote | `projects/p10-amr-quote` and `projects/p06x-charger-planner` copied in unchanged. `tools/factory_quote.py` joins them, `quote/factory_inputs.yaml` holds 39 inputs (each with a unit and a source), and `make quote` writes `quote/factory-quote.md` | 125577a, fb03480, b103a15 |
| 4. Demo scripts | `tools/demo.sh` (`make demo`, `make demo-dry-run`) and `tools/record_demo_video.sh` (`make demo-video`), both with `--dry-run`. Every container gets `ROS_DOMAIN_ID` and `GZ_PARTITION` from variables (default 42 and poc2-demo). **Written, not run.** | 23548b5, aaf287a |
| 5. CI file | `.github/workflows/poc2-tests.yml`: a plain-Python job and a colcon job in the image built from the Dockerfile, with `test_navigation` excluded. **Not pushed.** | 0e5b6e9 |
| Review | CodeRabbit found 13 items. 11 were fixed; 2 were wrong (see below) | d317a41 |

**Factory quote result (assumed prices, not a real quote).** The answer is 2 robots and 1 charger. One charger loses 0.00 % of throughput with the threshold charging policy. (Q10 update: with the charger run now covering both shifts back to back, still 1 charger and 0.00 %, best policy scheduled charging.)
- Capex: robots ₹50,00,000, charger ₹1,50,000, total ₹51,50,000.
- Labour saved: ₹15,60,000 a year. Running cost: ₹4,00,000 a year. Net saving: ₹11,60,000 a year.
- Payback: 53.3 months.
- 37 of the 39 inputs are marked "assumed". Only the floor layout and the 0.5 m/s top speed come from POC2 files, and the check refuses a source line that does not hold the value.

**Review: what was fixed**
- Demos share one MQTT broker and the same VDA 5050 topics. Different `ROS_DOMAIN_ID` and `GZ_PARTITION` values do not separate them. `demo.sh` now refuses to start while any `poc2-stack-*` container runs, and refuses a busy dashboard port. This one-demo rule also stops the cleanup from stopping a broker that another demo still uses.
- The video script sent its order about 40 s before the bridge was up. It now waits until `/api/status` shows `robot_connection: ONLINE`, which the bridge publishes as a retained message.
- The video script left ffmpeg recording after a failed order. It now stops ffmpeg on every exit.
- The source check accepted the value 0 on a line that says 0.5. It now matches whole numbers only; 5 tests were added.
- The wording of four cards was corrected; one card's hand formula was missing the `/ 3600` step.

**Review: what was wrong.** "The amr service may use `network_mode: host`" is wrong: `poc-shared/docker-compose.yml` has no host networking. Because of that, the broker-host blocker below is real.

### How it was verified

| Check | Result |
|---|---|
| Quote tests and p10 tests together (`pytest tests/test_factory_quote.py projects/p10-amr-quote`) | 90 passed (12 + 5 new + 73) |
| p06x tests, run from its own folder | 21 passed |
| `python3 tools/factory_quote.py --check` | page up to date |
| Demo dry-run tests (`tests/test_demo_scripts.py`) | 11 passed |
| `bash -n` on both scripts | pass (shellcheck is not installed) |
| `make -n demo` | `ROS_DOMAIN_ID=42 GZ_PARTITION=poc2-demo bash tools/demo.sh`; overrides pass through |
| CI YAML: `yaml.safe_load` | parses; jobs `python` and `colcon` |
| The CI python job's commands, run on the PC | `make check` OK; mission + Nav2 config 34 passed; quote + demo + p10 96 passed; p06x 21 passed |
| The CI colcon command, run once with the existing image | 35 tests, 0 errors, 0 failures, 1 skipped |
| Card checker / harness | `learning coverage OK: 92 file(s)`; `harness check: 0 new` |

### What's left

- **New step-6 blocker:** `poc-shared/contracts/mqtt_topics.json` sets the broker host to `127.0.0.1`. The bridge reads the host from that file and ignores compose's `MQTT_HOST`. Inside the amr container, `127.0.0.1` is the container itself, so the bridge cannot reach the broker. The fix is to let `MQTT_HOST` override the file, or set the host to `broker` for container use. `demo.sh` preflight names this blocker; it was not fixed tonight because the contract is shared with Flow 1.
- A real run of `make demo` is blocked by three things that preflight checks: the image has no paho-mqtt, the PC Python has no FastAPI/uvicorn/paho, and the broker host above.
- **Recording risk:** the PC desktop is Wayland. ffmpeg x11grab sees X11 windows only, so the browser may record black. Untested. Fallback: the GNOME recorder plus `make demo`.
- The old targets `make sim`, `slam`, `localize` and `test` still set no `ROS_DOMAIN_ID` or `GZ_PARTITION`. I left them for Flow 1.
- When the colcon command is run on the PC, it leaves root-owned `build/`, `install/` and `log/` folders in `ros2_ws`. They are git-ignored, but the card checker scans them, so remove them after a local run. I removed mine.
- The CI file has never run on GitHub; the first push will show whether the disk-space step is enough for the desktop-full image.
- `README-ship-draft.md` still says the quote is not joined; update it at step 9.

### Open questions for Karthik (round 2)

5. Shall I fix the broker host (let `MQTT_HOST` override `mqtt_topics.json`)? It touches the shared contract that Flow 1 also uses.
6. Are there real prices for the quote (robot price, wage, charger, orders per hour)? Today 37 of 39 inputs are assumed.
7. Shall the copied `p10-amr-quote` and `p06x-charger-planner` stay as copies in POC2, or be merged from their own branches into `build/poc-24h`?
8. Shall the old make targets (`sim`, `slam`, `localize`, `test`) also get `ROS_DOMAIN_ID` and `GZ_PARTITION`?
9. Shall `.github/workflows/poc2-tests.yml` be pushed? It runs on push to `build/poc-24h` and `build/poc2-flow2`.

## Round 3 (jobs 6 to 10), 2026-11-29

No simulator and no ROS node were started. Docker was used only for throwaway containers with no network, with `-e ROS_DOMAIN_ID=77 -e GZ_PARTITION=flow2` set: listing the docking packages, reading `robot_navigator.py`, and `gz sdf -k`. The image was not rebuilt. `projects/poc-shared/contracts/*` was not edited.

| Job | Commit | What changed |
|---|---|---|
| 6 Broker host | c7025c2 | `MQTT_HOST` / `MQTT_PORT` now override the host and port from `mqtt_topics.json`, in `amr_vda5050/config.py` (`broker_address`). The contract file is unchanged. Empty values count as unset, and a bad port is refused with the variable's name. 18 tests in `tests/test_broker_env.py`. The demo preflight now checks that compose sets `MQTT_HOST=broker` instead of refusing `127.0.0.1`. |
| 7 Isolation | 3108c40, dd100af | `build-ws`, `sim`, `slam`, `localize` and `test` pass `ROS_DOMAIN_ID` / `GZ_PARTITION` (shared default 42 / `poc2-demo`, the same as `demo`). A new `make ids` refuses bad values. `demo.sh` refuses to start while another `amr` container runs. 15 new `make -n` dry-run tests (26 in all). None of the targets was run. |
| 8 Lab sheets | 04211d0 | `learn/labs/`: README (start-up block, frames note) and steps 3, 4 and 5. Seven labs: huge inflation radius, obstacle layer removed, Collision Monitor zones shrunk (through a `/tmp` copy of decisions), station inside a shelf, world coordinates used as map coordinates, dock moved 0.5 m, docking server missing. Each gives the break, what you will see, the restore and the quoted lines. Nav2 docs are quoted from the GitHub source of docs.nav2.org, because the old page addresses return 404. **Written, not run.** |
| 9 Factory draft | 9319728 | New `worlds/factory.sdf`: 3 machines and a 3-part assembly line that reuse the warehouse's collision boxes, so the saved map stays valid, plus flat station pads. Also `config/factory_stations.yaml` (5 stations, map frame) and `amr_mission/config/mission_factory.yaml`. The warehouse world is untouched. `gz sdf -k`: Valid (both worlds). 13 tests in `tests/test_factory_stations.py`, including "every station sits in a free cell of the saved map, at least the robot radius from an obstacle" (clearances 0.71–0.79 m). 4 cards. CI runs the new tests. |
| 10 Real prices | a0e7c34 | 4 inputs now cite `quote/sources.md`: AMR price, wage, overhead and shift length. Each line carries a URL, the quoted words and an OFFICIAL / SECOND-HAND label. The tool's existing check (the cited line must hold the number) covers them. **33 of 39 inputs are still assumed.** Expected test numbers were updated to the tool's output. |

**The job 10 result that matters.** The old example wage was Rs 250 an hour. The central legal minimum for warehouse loading (unskilled, Area A, from 1 Oct 2026) is Rs 840 a day, or Rs 105 an hour. With overhead 1.29, one robot's labour saving falls from Rs 15,60,000 to **Rs 6,50,160 a year**. Two robots at Rs 25 lakh each then **pay back in 247 months (about 20 years), against 53.3 before**. At minimum wage this two-robot quote does not sell. Real factory pay is higher than the floor, so the truth lies between the two. The buyer's payroll decides it.

Sources for job 10, each in `quote/sources.md`:

- AMR price Rs 25,00,000: Virya AMR 10 (Bengaluru, 1 t towing), IndiaMART list price. Second-hand: a listing, not a quote. Other listings seen in a search snippet: Rs 15–30 lakh.
- Wage Rs 840 a day: the consolidated central VDA table "with effect from 1 October 2026", hosted by staffnews.in. Second-hand host.
- 8-hour shift: OSH Code 2020 s.25(1)(a), "eight hours in a day", from the PRS India copy. Second-hand host.
- ESI 3.25 %: esic.gov.in. **Official**, opened tonight.
- EPF 12 % and EDLI 0.5 %: EPFO FAQ, read from a search snippet only (the page returned 404). Bonus 8.33 %: from memory of the Act, not opened.

Not found or not usable:

- Electricity tariff: the quote has no electricity input, so none was looked up.
- Charger price: none found.
- Working days: 300 stays assumed, because the OSH Code s.26 six-day week gives only an upper bound of 312.

**How verified:**

- CI test lines: 182 passed (POC2 + p10) and 21 passed (p06x).
- `factory_quote.py --check`: up to date.
- `check_learning_coverage.py`: 97 files OK.
- `COVERAGE.md`: 70 of 70 files mapped.
- Harness `check --full`: 0 new.
- `make check`: passes. It lints `factory.sdf` too.
- The 2 `test_radish_to_bag.py` failures (no `rosbags` on the PC) are unchanged from round 1.

**What's left (heads-ups for Flow 1; none of these files were edited):**

- **The mission will hang at the dock step.** No launch file starts `opennav_docking`, and `lifecycle_manager_navigation` does not list it, so `dockRobotByID` waits forever (`robot_navigator.py` lines 410-412). Fix: add a `docking_server` node to `nav.launch.py` and to `node_names`. Lab 5.2 shows the hang.
- `docking.yaml` still holds the placeholder `[6, 0, 0]`. The real charger is at map (-6.5, 8.0). The `mission.yaml` stations are placeholders too.
- `test_navigation.py` defaults `AMR_WORLD` to `depot`, which matches neither world, so its obstacle spawn would fail.
- Using `factory.sdf` needs a `world` launch argument in `sim.launch.py`. `mission_factory.yaml` is not installed by `setup.py` yet.
- The `warehouse.sdf` card says visuals are invisible to the lidar. That may be wrong for `gpu_lidar`, which renders what it sees (second-hand). The factory draft avoids the question: new visuals stay inside the old collision boxes or lie flat on the floor.
- Demo preflight: 2 blockers remain. The image has no `python3-paho-mqtt` (open question 1), and the PC's Python has no fastapi, uvicorn or paho (open question 2). The broker-host blocker is fixed.

### Open questions for Karthik (round 3)

10. Which wage should the quote use: the legal minimum (Rs 105 an hour, payback 247 months) or a real payroll figure? Do you know a factory or 3PL (third-party logistics firm) whose operator pay you could ask for?
11. Should the quote get an electricity input and a charger price? Neither exists today, and no charger price was found.
12. Should the factory world replace the warehouse at step 4, with a `world` argument added to Flow 1's `sim.launch.py`? Or should both stay?
13. May I add the docking server to `nav.launch.py`? It is Flow 1's file, and without it the mission hangs at the dock.
14. Should the seven lab sheets be run together with Flow 1, after step 5, as the explain-back prep?

## Round 4 (jobs 11 and 12), 2026-11-29

No simulator or ROS node was started. Docker was used only for a test-style run (ROS_DOMAIN_ID 77, GZ_PARTITION flow2) that builds the launch description without running it.

### What changed

| Commit | What |
|---|---|
| `c5504b1` | Job 11. `nav.launch.py` starts the docking server (`opennav_docking`, Nav2 Jazzy 1.3.13) behind `use_docking` (default true), and `lifecycle_manager_navigation` activates it. The node list and parameter merge moved to plain-Python `nav_layout.py`, so tests run without ROS. `docking.yaml` charger_1 pose: map (-5.95, 8.0, pi), worked out from the world's charger box. New `test_docking.py`. |
| `bfa1509` | Job 11 cards and lab 5: `nav.launch.py` card rewritten, new `nav_layout.py` and `test_docking.py` cards, lab 5.1 moves the dock through `docking_params_file`, lab 5.2 uses `use_docking:=false`. CI runs `test_docking.py`. |
| `9f5d77f` | The quote's charger moved from the old placeholder to the real dock pose. Robots (2), chargers (1) and every rupee figure stayed the same. |
| `185c8f1` | Job 12. `tools/business_case.py` + `quote/scenarios.yaml`: 3 shift counts x 2 day counts x 3 wages x 3 robot prices = 54 full quote runs, break-even employer cost per hour, and the fewest shifts for a 36-month payback. The section "When an AMR pays off in an Indian factory" sits on the quote page right after the answer. Official MoSPI ASI 2024-25 wages added to `quote/sources.md` lines 28-35. `test_business_case.py` pins every number with a hand formula. |
| `4926e31` | Job 12 cards: `business_case.py`, `scenarios.yaml`, `test_business_case.py`. COVERAGE: 75 of 75 files mapped. |
| `5b996bb` | CodeRabbit fixes (5 of 8 findings were real; see below). |

**Job 11, the docking package (official sources):**

- Jazzy ships `opennav_docking` 1.3.13, executable `/opt/ros/jazzy/lib/opennav_docking/opennav_docking`. Checked inside the image with no node started.
- The action is named `dock_robot` (`docking_server.cpp`, jazzy branch, lines 75-76). The mission's client uses the same name: `ActionClient(self, DockRobot, 'dock_robot')` (`robot_navigator.py` line 101).
- Nav2 docs (docs.nav2.org, configuring_docking_server): "`dock_plugins` and either `docks` or `dock_database` are required."; `dock_collision_threshold` default 0.3: "the robot will not check for collisions within this distance from the dock pose".
- The keys in `docking.yaml` were checked against Nav2's own example: `nav2_bringup/params/nav2_params.yaml` in the image, lines 405-456.

**Job 12, the answer (payback in months; target 36, assumed):**

| Change from the base (2 shifts, 6 days, legal minimum, list price) | Payback |
|---|---|
| Base | 247 |
| 1 shift | never (loses Rs 74,920 a year) |
| 3 shifts | 107 |
| 7 days a week | 172 |
| Official average factory worker (ASI 2024-25) | 479 |
| Official pay per person engaged (upper bound) | 127 |
| Robot -20 % | 151 |
| Robot -40 % | 92 |
| Legal minimum + 3 shifts + 7 days + robot -40 % (best at the minimum) | 42 |
| Upper-bound pay + 3 shifts + robot -40 %, 6 days / 7 days | **35 / 29** (the only 2 of 54 within 36) |

- Break-even at 2 shifts, 6 days, list price: Rs 83 per worked hour just to break even each year, and Rs 441 for a 36-month payback. The legal minimum costs the factory Rs 135.
- The official average factory worker costs Rs 110 per worked hour, below the Area A minimum (Rs 135). So the minimum wage is not a low guess.
- Why it is weak: 40 moves an hour x 90 s = 1.0 person-hour of work per hour, so 2 robots costing Rs 51.5 lakh replace about one worker per shift.

### How it was verified

- CI test lines on the PC: 50 passed, 2 skipped (mission, nav config, docking; the 2 skips need ROS), 173 passed (POC2 + p10), 21 passed (p06x).
- Inside the image (test-style Docker run, no node started): `test_docking.py` 16 of 16 passed at `c5504b1`. The launch description builds with 13 nodes (docking on) and 12 (off). The 2 tests added in `5b996bb` are plain Python and ran on the PC only.
- `factory_quote.py --check`: up to date. `make check`: passes. `check_learning_coverage.py`: 102 files OK. Harness `check --full`: 0 new.
- CodeRabbit reviewed every round 4 change: 8 findings. 5 were fixed, each with a test or a doc fix:
  - a params file that already lists `docking_server` would hang the manager with `use_docking:=false`;
  - lab 5.1's excerpt put the plugin keys under the dock;
  - edited quote inputs would be compared against a stale base;
  - the base verdict ignored the target;
  - a file without the 7-day option would crash.
- The other 3 were not fixed:
  - "a missing scenarios file crashes": refuted, a test covers it;
  - "docking bypasses the Collision Monitor": true, and the same as Nav2, see heads-ups;
  - one duplicate of the first finding.

### What's left (heads-ups for Flow 1)

- **The docking server publishes `cmd_vel` straight to the robot**, the same as Nav2 Jazzy's own launch. So the Collision Monitor's PolygonStop does not guard the final docking approach, and Nav2 skips its own collision check inside 0.3 m of the dock. That is fine in the sim; a real robot needs a decision (open question 17).
- POC2's `behavior_server` is not remapped to `cmd_vel_nav`, unlike Nav2's own launch, so recovery moves (spin, back up) also skip the Collision Monitor. This was already true before tonight and was not changed.
- The dock pose is worked out from the world file and the saved map, not driven. The charger block (0.2 m tall) is below the lidar (about 0.275 m), so it is not on the saved map. The first real check is step 5 in the sim.
- The full colcon run in CI was not run locally tonight; only `test_docking.py` ran in the image.
- The docking controller block uses Nav2 defaults.
- `nav.launch.py` is Flow 1's file. The change lives on this branch only, until it is merged (open question 15).

### Open questions for Karthik (round 4)

15. Should Flow 1 take the `nav.launch.py` docking change (this branch), or add the docking server its own way?
16. What payback would a buyer accept: 36 months (my assumption), 24, or 48? It decides which cells turn bold.
17. On a real robot, must the Collision Monitor also guard the docking approach? Then the docking server needs a `cmd_vel` remap through the monitor, which Nav2's own launch does not do.
18. Can you get a real number for any one factory: operator pay per hour, shifts, or moves per hour? Each one moves the answer more than any price cut.
19. Given that the business case says no at the legal minimum, should the POC2 pitch move to 3-shift sites with higher pay (auto parts, electronics), or to selling on safety and traceability rather than labour saving?


## Round 5 (jobs 13 to 16), 2026-11-29

### What changed

| Job | Commit | Result |
|---|---|---|
| 13. Merge rehearsal | `3054c27` | `learn/MERGE-REHEARSAL.md`. This branch merges into a throwaway copy of `build/poc-24h f0da486` with **0 conflicts** (Flow 1's branch had no new commits since this branch started; its worktree was clean). The note lists the 8 files most likely to conflict once Flow 1 commits again, how to resolve each, and the command list for the real merge. The throwaway copy was removed with `git merge --abort` and `git worktree remove`. |
| 14. Full CI colcon run in the image | none needed | The colcon job of `.github/workflows/poc2-tests.yml` passed first time: **54 tests, 0 errors, 0 failures, 1 skipped**. Nothing to fix. |
| 15. Note for Flow 1 | `9a14409` | `learn/FLOW1-ADOPT.md`: per ship-plan step (3, 4, 5, 6, 7, 9) which commits to take, why, and the lab sheet. Recommends merging the whole branch, and warns that after the merge every target uses `ROS_DOMAIN_ID=42`, so a simulator started before the merge must be restarted with the rest. |
| 16. Step 8 research | this section | Five free real 2D-lidar recordings with licence, size and URL, below. Recommendation: keep the Intel Research Lab log. Nothing downloaded. |

### Job 14 detail: how the colcon job was run

The command block of the workflow's colcon step, word for word, with two changes I had to make, both stated here:

1. **Image `robo-poc2-amr:jazzy` instead of building `robo-poc2-amr:ci`.** The workflow's `docker build` step installs packages from the internet, and tonight's rules forbid downloads and rebuilding. So the workflow's build step itself is still untested; it is the only part of the CI file never run.
2. **A copy of `ros2_ws` in the session scratchpad was mounted instead of the repo's `ros2_ws`**, because the container runs as root and `colcon build` would leave root-owned `build/`, `install/`, `log/` folders in the worktree. The copy was taken from the committed files, so the code tested is the same.

Isolation and network exactly as written: `--network none`, `ROS_DOMAIN_ID=77`, `GZ_PARTITION=ci`, `POC_DECISIONS=/contracts/decisions.yaml`, contracts mounted read-only. No simulator and no ROS node started; Flow 1's two `robo-poc-amr-run-*` containers and the broker were not touched.

| Package / test file | Tests | Failures | Skipped |
|---|---|---|---|
| `amr_mission` (`pytest.xml`) | 23 | 0 | 1: "needs the repo layout above this folder; the container mounts only ros2_ws" (the same test runs and passes on the PC) |
| `amr_tests/test_nav_config` | 11 | 0 | 0 |
| `amr_tests/test_docking` | 18 | 0 | 0 (the 2 tests the PC skips, `nav2_simple_commander` and `POC_DECISIONS`, run and pass here) |
| `amr_vda5050`, `amr_bringup` | 0 | 0 | 0 (no colcon tests written for them) |
| **colcon test-result total** | **54** | **0** | **1** |

`test_navigation` was excluded with `-E test_navigation`, as the workflow says; it needs Gazebo (Flow 1's gate P2-3).

### Job 13 detail: tests on the merged copy

`make check` exit 0; mission + Nav2 config + docking 50 passed, 2 skipped (image-only, see above); quote, business case, demo dry runs, broker address, factory stations and p10: 173 passed; p06x: 21 passed; quote page "up to date". The merged files equal this branch's files, so the job 14 colcon result covers the merged copy too.

### Job 16: free real 2D-lidar recordings for step 8

> Added in Q10 (CodeRabbit): The bag holds no /tf. On replay, `make slam`'s EKF turns /odom into odom -> base_link (config/ekf.yaml odom0), but nothing publishes base_link -> laser (in the sim the robot model does), so slam_toolbox would drop every scan. Step 8 must also run `ros2 run tf2_ros static_transform_publisher --frame-id base_link --child-frame-id laser` with the laser offset from the log's PARAM lines (CodeRabbit, 2026-11-29; not run).

Step 8 = "Run a real lidar recording through the same SLAM" (ship plan). slam_toolbox needs odometry, not just scans. Its official README (https://github.com/SteveMacenski/slam_toolbox, read 2026-11-29): "This node subscribes to laser scan and odometry topics, and publishes map to odom transform and a map", and its tf requirement is "a valid transform from your configured odom_frame to base_frame". So a recording without wheel odometry does not fit directly.

Sizes come from the server's `Content-Length` header (a header request only; no file body was fetched).

| Recording | Robot and sensors | Format | Size | Licence (quoted) | Fits slam_toolbox? |
|---|---|---|---|---|---|
| **Intel Research Lab, Seattle** `http://ais.informatik.uni-freiburg.de/slamevaluation/datasets/intel.clf` | Laser + odometry ("The raw log data was provided by Dirk Hähnel") | CARMEN text log; `tools/radish_to_bag.py` already converts it to a ROS 2 bag with `/scan` and `/odom` (9 tests) | 16,433,447 bytes (16.4 MB); ground-truth relations file 265,713 bytes | Freiburg page: "These datasets are available under the Creative Commons Attribution License." Radish (https://radish.sourceforge.net/): "Data Sets are made available under the Creative Commons Attribution Licence" | **Yes**: scans + odometry, converter written and tested |
| MIT CSAIL Building, same Freiburg page `.../datasets/mit-csail.clf` | Laser + odometry ("provided by Cyrill Stachniss") | CARMEN, same converter should work (untested) | 3,843,167 bytes (3.8 MB) | same CC BY line | Yes (untested) |
| Freiburg building 079 `.../datasets/fr079.clf`; ACES Austin `.../datasets/aces.clf`; MIT Killian Court `.../datasets/mit-killian.clf` | Laser + odometry | CARMEN | 10.3 MB; 8.2 MB; 43.2 MB | same CC BY line | Yes (untested) |
| **MiR100 factory AMR** (Cartographer public data) `https://storage.googleapis.com/cartographer-public-data/bags/mir/landmarks_demo_uncalibrated.bag` | A real MiR100 industrial AMR: two laser scanners and wheel encoders. The official launch (`cartographer_mir/launch/offline_mir_100_rviz.launch`) remaps `scan_1` to `f_scan`, `scan_2` to `b_scan`, `imu` to `imu_data`, `odom` to `odom_enc` | ROS 1 bag; convert with `rosbags-convert --src foo.bag --dst foo` (official rosbags docs, https://ternaris.gitlab.io/rosbags/topics/convert.html; it "Refuses to convert unindexed rosbag1 files") | 43,744,123 bytes (41.7 MB, 180 s, per the data page) | https://google-cartographer-ros.readthedocs.io/en/latest/data.html: "Copyright 2018 The Cartographer Authors Licensed under the Apache License, Version 2.0" | Probably, with work: the launch sets `-use_bag_transforms=false`, so the laser and odom transforms must be rebuilt from `mir-100.urdf` (front laser at x 0.42, y 0.24, yaw 0.80 rad) and `odom_enc`. Not checked: whether the bag holds `/tf`. Name says "uncalibrated" |
| Deutsches Museum 2D backpack (same Cartographer page) `.../bags/backpack_2d/b0-2014-07-11-10-58-16.bag` (shortest) | Human-carried backpack: IMU + a horizontal lidar | ROS 1 bag | 37,809,346 bytes (38 MB, 149 s); others up to 480 MB | "Copyright 2016 The Cartographer Authors Licensed under the Apache License, Version 2.0" | **No, not directly**: no wheel odometry (`backpack_2d.lua`: `use_odometry = false`), and the laser is a multi-echo scan (`num_multi_echo_laser_scans = 1`), not a plain `LaserScan` |

Also seen, not recommended: the Revo LDS bag on the same Cartographer demos page (3.2 MB, a vacuum-cleaner lidar) and the PR2 Willow Garage bags (BSD-style licence quoted on the data page; no sizes listed there).

**Recommendation: keep the Intel Research Lab log** (it is already the decision in `projects/poc-shared/contracts/decisions.yaml`, `p2_5_real_log: intel_lab`). Why: it has scans and odometry, which slam_toolbox needs; the converter and its 9 tests already exist; it is the smallest well-known log (16.4 MB); its licence is CC BY with a quoted line; and the Freiburg relations file gives a scored accuracy check later. **Second choice, for the factory story: the MiR100 bag** (a real industrial AMR, Apache 2.0, 41.7 MB), but it needs the bag converted and the transforms rebuilt, so it is a stretch goal, not step 8's first map.

Heads-up: `decisions.yaml` holds the Intel URL as `https://...`. Tonight the `https` address timed out after 20 s while the `http://` address answered `200 OK` with the 16.4 MB size. If `--download` fails on the PC, try `http`. I did not edit the contract file (Flow 1's).

Download needs your yes: the Intel log (16.4 MB) into `projects/poc2-intralogistics-amr/data/radish/` (not committed), plus `rosbags` for the converter (not installed on the PC; round 1 found 2 converter tests failing for that reason).

### How it was verified

- Job 13: `git merge --no-commit --no-ff` output and an empty `git diff --name-only --diff-filter=U`; `git diff --cached build/poc2-flow2` empty; the CI plain-Python commands run in the copy (results above); afterwards `git worktree list` no longer shows the copy and `build/poc-24h` is still at `f0da486`.
- Job 14: `colcon test-result --verbose` total and the per-file JUnit XML counts in the run's build folder.
- Job 15: the Makefile defaults quoted in the note were read from the file (`ROS_DOMAIN_ID ?= 42`, `GZ_PARTITION ?= poc2-demo`); `f0da486`'s Makefile has no `ROS_DOMAIN_ID` at all.
- Job 16: every page quoted was read tonight; sizes from `Content-Length` headers.
- `python3 .harness/harness.py check --full`: 0 new after each commit.
- Not done: CodeRabbit on round 5. The round 5 changes are two Markdown notes and this section, no code.

### What's left (heads-ups for Flow 1)

- The rehearsal holds only for `f0da486`. Rerun it right before the real merge if Flow 1 has committed since.
- The CI workflow's `docker build` step has never run (it downloads).
- The `ROS_DOMAIN_ID=42` change means Flow 1's running simulator and anything started after the merge will not see each other until everything is restarted together.

### Open questions for Karthik (round 5)

20. May I download the Intel Research Lab log (16.4 MB, CC BY) and install `rosbags` so step 8's converter can run on the PC?
21. Should the real merge of this branch into `build/poc-24h` happen now (rehearsal clean), or after Flow 1 finishes steps 3 to 5?
22. Is the MiR100 recording worth a stretch goal after step 8 (a real factory AMR in the video), given it needs converting and its transforms rebuilt?
