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

## Q12: CodeRabbit on the p06x and p10 copies (2026-11-29, about 04:40-05:30)

**How it ran.** Two separate runs, the last 2 free reviews of the hour (no paid credits):
`coderabbit review --agent --committed --base-commit f0da486 --dir projects/p06x-charger-planner` (29 files, 13 findings) and
the same with `--dir projects/p10-amr-quote` (46 files, 11 findings). Each finding was checked against the code first.
**These copies now differ from their own branches** (`origin/build/p06x-charger-planner 7160af3`, `build/p10-amr-quote 340b73f`):
the backlog asked for the fixes here. Port the 6 commits below to those branches if they stay alive.
After all fixes the POC2 quote page is unchanged (`factory_quote.py --check`: up to date).

### p06x charger planner: 13 findings, 13 real, all fixed

| # | Finding | Checked against | Fix commit | Test (`test_review_fixes.py`) |
|---|---|---|---|---|
| 1 | An idle robot decided on a stale charge | `sim.py:_dispatch` checked the task before `_set_state` drained it; 50 Wh, 300 s at 360 W idle, 30 Wh task: ended at -10 Wh | 2138eca | `test_a_task_is_judged_on_the_charge_left_after_idling` |
| 2 | A task no full charge can carry blocked the queue forever | Head task above (target - reserve) x capacity: every robot charged, came back, could not take it, charged again; with `trip_s` 0 and no drain at one instant: the run never ended (confirmed: the old code hangs) | 2138eca: dropped, counted as lost, `unservable_tasks` in `RunResult` | `test_a_task_no_full_charge_can_carry_is_dropped_not_chased_forever`, `test_an_impossible_task_with_zero_trip_and_no_drain_ends` |
| 3 | A scheduled window with no task waiting sent nobody to charge | `_kick_idle` dispatched only while tasks were pending | 2138eca: `_window_opens` | `test_a_scheduled_window_sends_a_low_idle_robot_to_charge_with_no_task_waiting` |
| 4 | Idle drain stopped at a robot's last event, not at shift end | `run` collected `min_soc` and depleted time without a final drain | 2138eca | `test_idle_drain_runs_to_the_end_of_the_shift` |
| 5 | Waits still running at shift end were left out | `wait_s` grew only when a charge started | 2138eca | `test_a_robot_still_queued_at_the_end_counts_its_wait` |
| 6 | "Nothing meets the tolerance" fell back to `max_chargers` only | `planner.py:108`; the note promises "the lowest loss reached" and loss is not monotonic in charger count | 2138eca: lowest loss over every row; report headline names that row's count | `test_when_nothing_meets_the_tolerance_the_lowest_loss_row_is_recommended` |
| 7 | The scheduled window starts were missing from the recorded inputs | `inputs` kept scalars only | 2138eca: lists of numbers kept; schema and report updated | `test_the_scheduled_window_starts_are_recorded_and_shown` |
| 8 | Schema allowed `curves: []`, which crashes the report | `report.py:50` `max()` of nothing | 2138eca: `minItems: 1`, report uses a default | `test_the_schema_requires_curves_and_their_loss_range` |
| 9 | Schema allowed curves without the loss range the report prints | `report.py:66` reads both | 2138eca: both required | same test |
| 10 | A recommendation with null policy and loss crashed the report | schema allows nulls; `report.py:57` formatted them | 2138eca: "No recommendation" headline | `test_a_result_without_a_recommendation_still_renders` |
| 11 | README's repo-root test command used the root `.venv` | install steps create `projects/p06x-charger-planner/.venv` | 03c460f | doc |
| 12 | Battery card said a low knee understates charge time | `battery.py:charge_time_s`: a lower knee starts the taper earlier, so charging is slower | 03c460f: reversed | doc |
| 13 | Types card said field comments prevent unit errors | nothing checks units | 03c460f: "a convention" | doc |

All 10 new tests fail (9) or hang (1, killed after 10 s) on the old code. Demo answer unchanged: 3 chargers, threshold
policy; its loss 0.05 % -> 0.06 %; one-charger queue wait 8364 s -> 13338 s (now counts waits still running); README rerun.

### p10 AMR quote: 11 findings, 9 real and fixed, 1 real edge written down, 1 false alarm

| # | Finding | Verdict | Fix commit | Test |
|---|---|---|---|---|
| 1 | `import p10.cost` fails with only `src` on the path | Real, also `p10.fleet_sim` (both raised `ModuleNotFoundError: p10_types`; the CLI hid it by importing `p10.quote` first) | 35b5aea: same path line as `floor.py` | `test_contracts.py::test_cost_and_fleet_sim_import_on_their_own` |
| 2 | NaN or infinite rupees accepted | Real: `.nan` passed (`NaN < 0` is false) and counted as supplied | 35b5aea | `test_decisions_rejects_values_outside_their_range` (4 cases), `test_decisions_keep_the_boundary_values` |
| 3 | `peak_factor` 0.5 and `warmup_hours` -1 accepted | Real: `decisions.yaml` says "1 or more" | 35b5aea | same |
| 4 | Fleet card had the traffic limit backwards | Real: robots that never wait make trips faster, so the fleet can come out too small | 3258c75 | doc |
| 5 | Floor card: "points within 0.01 m are one node" | Real: `round(x, 2)` puts 0.004 and 0.006 on different nodes | 3258c75: card and code comment | doc |
| 6 | Floor card spur example inside the 5 cm tolerance | Real | 3258c75: 0.08 m | doc |
| 7 | SPEC D3 and D6 did not say to run from the project folder | Real | 3258c75 | doc |
| 8 | SPEC D6 wrote both reports to one `out/` and then diffed them | Real | 3258c75: `out/d6a/`, `out/d6b/` | doc |
| 9 | PC_CHECKS `cd` steps break the next step's path | Real; the file says "do not edit earlier entries" | 3258c75: appended note with subshell commands | doc |
| 10 | An order queued at the counted end can be "unserved" only because the run stops | Real edge, not changed: a queued order can need up to two worst trips. Tried in memory with a cutoff of 2 x the worst trip: the POC2 quote stays at 2 robots. Changing it would change p10's own demo numbers; revisit if a quote sits on the edge. | none | none |
| 11 | `tests/test_floor.py` and `test_world_sdf.py` cannot import `p10_types` on their own | False alarm: they import `p10.floor` first, which adds `contracts/`; each passes alone (16 and 7) | none | none |

### Verification (PC, plain Python 3.12)

```
(cd projects/p06x-charger-planner && python3 -m pytest -q)        # 31 passed (was 21)
python3 -m pytest -q projects/p10-amr-quote                       # 79 passed (was 73)
python3 tools/factory_quote.py --check                            # up to date
python3 -m pytest -q tests/test_factory_quote.py tests/test_business_case.py   # 53 passed
```
CodeRabbit could not review these fixes: no free reviews were left this hour. Self-review only.

## Q24: CodeRabbit re-review of everything since e5b27d8 (2026-11-29, 08:2x)

`coderabbit review --agent --base-commit e5b27d8`: 15 files reviewed, all notes (no code changed since e5b27d8), 7 findings. All 7 checked against the files, the image and the official VDA 5050 3.0.0 text; **all 7 real, all fixed in notes, 0 false alarms**.

| # | File | Finding | Verdict and fix |
|---|---|---|---|
| 1 | `RESTUDY-steps-6-9.md` 5 | says rebuild with `python3-paho-mqtt` | real: apt has 1.6.1, the code needs 2.x (`STEP6-LIVE-CHECKLIST.md` 15-24); now says pip `paho-mqtt==2.2.0` |
| 2 | `labs/step6-fleet-order-break-it.md` 4 | same apt package | real, same fix |
| 3 | `MORNING-DECISIONS.md` 20 | pause meanings reversed | **real, and the code has it backwards too**: VDA 5050 3.0.0 section 6.2.3 says startPause "Activates the pause mode", stopPause "Deactivates the pause mode"; `bridge.py` 131-133 stops the robot on stopPause. Item 2, lab 6.3 and the ship draft rewritten; the code fix still waits for Karthik's yes (new sentence in item 2) |
| 4 | `STEP6-LIVE-CHECKLIST.md` 223 | curl does not show the HTTP status | real; added `-w '\nHTTP %{http_code}\n'` |
| 5 | `STEP6-LIVE-CHECKLIST.md` 235-239 | gate wants `errors: []` but `batteryUnknown` is always there | real (`ros_node.py` 28, `tests/test_vda5050_e2e.py` 419); gate now allows only that warning |
| 6 | `STEP6-LIVE-CHECKLIST.md` 162 | no AMCL initial pose step | real: the image's stock `nav2_params.yaml` has no `set_initial_pose`; added a `/initialpose` command (map (0,0) assumed, unchecked) and the RViz fallback |
| 7 | `labs/README.md` 3 | says NOT RUN although labs 7.x and 9.1-9.3 ran | real; now splits run and not-run labs |

Not run: nothing in the simulator; the initial pose command and the gate wording are checked live only in step 6.
