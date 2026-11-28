# Night review, 2026-11-29 (backlog job Q6)

Scope (Q6, extended during Q7): every commit on `build/poc2-flow2` after `f0da486` (49 commits, 160 files). Code and configs were read line by line;
notes and cards were read only where they describe code that changed. Looked for: real bugs, silent failures
(swallowed errors, wrong defaults, loosened checks). Nothing was run in the simulator.

## Fixed (each with a test)

| # | File | What was wrong | What could happen | Fix commit | Test |
|---|---|---|---|---|---|
| 1 | `tools/factory_quote.py:check_source` | The "source line holds the value" check accepted a number glued to letters or followed by a comma group. | Value 2 passed against a line that only says `P2-3`; value 1 passed against `Rs 1,290`. A wrong price could be marked "sourced". | c758146 | `tests/test_factory_quote.py::test_a_value_must_match_a_whole_number_on_its_line` (3 new cases) |
| 2 | `tools/factory_quote.py:main` | A `--scenarios` file named on the command line that does not exist was treated like "no scenarios file": the business case was silently left off the page. | A typo writes a quote page without the "when does it pay off" section, and exit 0. | 45adb26 | `tests/test_business_case.py::test_a_named_scenarios_file_that_does_not_exist_is_an_error` |
| 3 | `tools/business_case.py:load_scenarios` | Only the base days and wage were checked. A scenarios file without 2 shifts or the list price (1.0) crashed later with a bare `KeyError: (2, 'six_day', ...)`. | Cryptic error instead of a plain one. | 45adb26 | `test_scenarios_without_the_base_row_are_refused` (2 cases) |
| 4 | `tools/factory_quote.py:mean_trip_to_charger_s` | A floor with chargers but no pick or dock station divided by zero; `main` does not catch `ZeroDivisionError`. | Traceback instead of an input error. | 45adb26 | `test_a_floor_with_no_work_stations_is_refused` |
| 5 | `launch/nav.launch.py:is_true` | Only the exact word `true` counted as true; every other word, including `1` and typos, meant false. | `use_docking:=ture` (or `:=1`) starts Nav2 with no docking server and no warning; the mission's dock step then waits for a server that is not there. | df46134 | `amr_tests/test_docking.py::test_launch_switches_read_true_and_false`, `test_a_misspelt_launch_switch_stops_the_launch` (8 cases); logic moved to `nav_layout.parse_bool` |
| 6 | `launch/nav_layout.py:NAV_NODES` (older than tonight: same in `f0da486`) | The behaviour server (spin, back up, drive on heading) had no `cmd_vel` remap, while Nav2 Jazzy's own `navigation_launch.py` remaps it to `cmd_vel_nav`. | Recoveries drove the wheels directly, past the smoother and the Collision Monitor. | 51d6845 | `amr_tests/test_docking.py::test_only_the_docking_server_bypasses_the_collision_monitor` |

## Real, handled by later backlog jobs (not fixed here)

| What | Where | Job |
|---|---|---|
| Robot front edge: `zone_geometry.py` and `docking.yaml` use different numbers for where the robot body ends (5 cm apart). | `launch/zone_geometry.py`, `config/docking.yaml:24-27` | Q7: fixed in 7c837b2 (both read `models/amr/model.sdf`) |
| The docking server's `cmd_vel` goes straight to the robot, not through the Collision Monitor. | `launch/nav_layout.py:48-51` | Q7: `learn/DECISION-docking-safety.md`, waits for Karthik |
| `record_demo_video.sh` sends the warehouse order from `mission.yaml`, not the factory mission. | `tools/record_demo_video.sh:33` | Q8 |

## Real, small, left as they are

| What | Where | Why left |
|---|---|---|
| If `docker compose ps` itself fails, `demo.sh` assumes the broker is down, runs `up -d broker` (a no-op if it was up) and then stops that broker on exit. | `tools/demo.sh:143-146` | Needs a live Docker to test; harm is one broker restart. Fix when the demo is first run (step 9). |
| In `STACK_CMD`, a launch that fails in the background does not stop the chain; the bridge still starts. | `tools/demo.sh:72-76` | Same: shows up on the first real run; the video script already waits for the bridge's ONLINE message. |
| `tests/test_radish_to_bag.py`: 2 tests fail on the PC with `ModuleNotFoundError: rosbags` instead of skipping. | `tests/test_radish_to_bag.py:86,102` | Older than tonight (commit 01a7359); installing rosbags needs Karthik's yes (backlog "needs yes"). |
| Charger tolerance not met only prints "tolerance NOT met" on the page; exit stays 0. | `tools/factory_quote.py:309` | Shown in the answer table in plain words; a fail would hide the robot answer. Design choice, kept. |

## False alarms (checked, not bugs)

- `amr_vda5050/config.py:broker_address`: empty `MQTT_HOST` falls back to the file (intended, tested); `MQTT_PORT=1883.0`, `true`, `0` and `70000` are all refused.
- `zone_geometry.find_decisions_file` / `mission_logic.find_decisions_file`: the environment variable returns a path even if the file is missing, but the next read raises `FileNotFoundError` with that path, so nothing is silent.
- `test_mission_logic.py`: outside the repo and outside Docker, `DECISIONS` points at `/contracts/decisions.yaml`; the tests then fail loudly, not pass.
- `nav_layout.merge_parameters`: a missing zone name raises `KeyError`; a custom params file that lists `docking_server` is cleaned (already tested).
- `business_case.section`: the base check compares only payback months, but payback is built from capex and net, so any change to robots, chargers or rupees changes it.
- `record_demo_video.sh`: under `set -e` a failed order POST or a failed ffmpeg ends the script, and the `EXIT` trap stops ffmpeg and the demo. The status grep allows FastAPI's compact JSON (`"robot_connection":"ONLINE"`).
- `demo.sh` preflight: `docker ps` failing yields an empty list, but the image check before it already reports "missing: docker" or the image.

## Verification

```
python3 -m pytest -q tests/test_factory_quote.py tests/test_business_case.py      # 50 passed
python3 -m pytest -q ros2_ws/src/amr_tests/test_docking.py ros2_ws/src/amr_tests/test_nav_config.py   # 35 passed, 2 skipped (need the image)
python3 tools/factory_quote.py --check                                             # up to date (page unchanged)
```

## Q10: CodeRabbit review of the branch (2026-11-29, about 04:20-05:00)

**How it ran.** `coderabbit review --agent --committed --base-commit f0da486` (CLI 0.9.7) refused the whole branch:
"This PR contains 163 files, which is 13 over the limit of 150". So the review ran on the POC2 folder only:
`--dir projects/poc2-intralogistics-amr` (85 files, one of the 3 free reviews per hour; no paid credits). **Not reviewed
by CodeRabbit:** `projects/p10-amr-quote` (46 files) and `projects/p06x-charger-planner` (29 files). They are unchanged
copies of `build/p10-amr-quote 340b73f` and `origin/build/p06x-charger-planner 7160af3`; fixing them here would make
them drift from their own branches, so review them on those branches. 12 findings came back, all "major"; each was checked
against the code before acting.

### Fixed (each with a test): 8 findings in 7 rows

| # | Finding | Checked against | Verdict | Fix commit | Test |
|---|---|---|---|---|---|
| 1 | VDA 5050 last will is OFFLINE | official `connection.schema` (3.0.0, saved in `poc-shared/tests/data`): "The last will message is to be configured with the connection state set to CONNECTIONBROKEN"; OFFLINE = "gone offline in a coordinated way" | Real, older than tonight (B6) | 7f65105 | `tests/test_mqtt_goodbye.py` (5), `poc-shared/tests/test_vda5050_schema.py` updated |
| 2 | A retained ONLINE from an earlier run can pass `record_demo_video.sh`'s readiness check (2 findings) | `mqtt_link.stop` did `loop_stop` then `disconnect` and never sent OFFLINE; paho docs: the will is "NOT send if the client disconnect cleanly", and `loop_stop` "don't guarantee that publish packet are sent, use wait_for_publish" | Real: every clean stop left ONLINE retained. Now a retained OFFLINE goodbye (waited up to 2 s), then disconnect, then loop_stop | 7f65105 | same file: order publish -> disconnect -> loop_stop, unconfirmed goodbye logged |
| 3 | SLAM's EKF is on simulated time even with `use_sim_time:=false` | `slam.launch.py`: EKF had a typed `True`, slam_toolbox got the argument | Real, older than tonight | 0cd459e | `tests/test_launch_clock.py` (2; fails on the old file) |
| 4 | Ship draft's navigation test command is on ROS domain 0 while `make sim` is on 42 | Makefile `ROS_DOMAIN_ID ?= 42`; draft said only "in the container" | Real (from tonight's domain change) | 07c6e70 | `tests/test_ship_draft_commands.py` |
| 5 | Charger simulation runs one 8 h shift whatever the roster | `factory_quote.p06x_config`: `horizon_s` = shift hours only; `tasks_per_year` uses shifts x hours | Real: 2- and 3-shift floors started near full and were never drained by later shifts. Now hours x shifts, break windows repeated each shift. Base case still 1 charger, 0.00 % loss (best policy now scheduled), payback unchanged | 2f1eb46 | `test_the_charger_simulation_covers_every_shift_back_to_back` (3 cases) |
| 6 | Two demos started together can both pass preflight | `demo.sh` preflight only scans `docker ps` | Real (a race) | ad569db | `test_a_second_demo_is_refused_while_the_lock_is_held`, `test_the_lock_comes_before_preflight_and_dry_runs_skip_it` |
| 7 | Background demo can stop on terminal input (SIGTTIN) | `record_demo_video.sh`: `set -m`, then `demo.sh &` with the terminal as stdin; `compose run` keeps stdin open by default | Real | ad569db | `test_record_starts_the_demo_without_terminal_input` |

### Real, written down (not testable on the PC): 1 finding, plus 1 limit left by fix 2

| Finding | What was done |
|---|---|
| The Intel lidar bag (step 8) holds no `/tf`; slam_toolbox needs odom -> base_link and base_link -> laser | Checked: `radish_to_bag.py` writes only `/scan` and `/odom`. On replay the SLAM EKF makes odom -> base_link from `/odom` (`ekf.yaml` odom0), but base_link -> laser must come from a hand-started `static_transform_publisher`. Written in the converter, its card, ship draft row 7 and the night report (6338880). Needs rosbags (Karthik's yes) to run. |
| After a hard kill (no clean stop) the stale ONLINE stays until the broker's keep-alive runs out (about 90 s) | Written in the `record_demo_video.sh` card: wait that long before a rerun on the same broker. |

### False alarms or already decided: 3 findings

| Finding | Why |
|---|---|
| `zone_geometry.py` reads `models/amr/model.sdf` at import; is it installed? | `amr_bringup/CMakeLists.txt:8` installs `launch config worlds models` into the same share folder, and `MODEL_SDF` is `<share>/launch/..` + `models/amr/model.sdf`, so the path holds in the source tree, a symlink install and a copy install. |
| Docking commands bypass the Collision Monitor (2 findings: the card and `nav_layout.py:51`) | Known and already written up for Karthik in `learn/DECISION-docking-safety.md` (Q7): Nav2's own default; options A-D, recommendation A. Not changed without his yes. |

### Verification (PC, plain Python 3.12, no simulator)

```
make check                                                                     # exit 0
pytest amr_mission/test test_nav_config.py test_docking.py                     # 61 passed, 2 skipped (need the image)
pytest the 8 tests/*.py files in CI + ../p10-amr-quote                         # 197 passed
(cd ../p06x-charger-planner && pytest)                                         # 21 passed
(cd ../poc-shared && pytest tests/test_vda5050_schema.py)                      # 20 passed
python3 tools/factory_quote.py --check                                         # up to date (page rebuilt in 2f1eb46)
python3 .harness/harness.py check --full                                       # 0 new
```
`poc-shared/tests/test_dashboard.py` was not run: the PC Python has no FastAPI (known blocker, step 6).
