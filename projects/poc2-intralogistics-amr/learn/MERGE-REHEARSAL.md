# Merge rehearsal: `build/poc2-flow2` into `build/poc-24h`

Done 2026-11-29 (night Flow 2, round 5, job 13) in a throwaway copy, and **rerun the same night (backlog Q11, about 05:00) after the Q6-Q10 fixes**. Nothing was committed to either real branch either time. The tables below are the Q11 rerun; round 5's numbers are kept in brackets where they changed. A "merge rehearsal" means: try the merge in a copy you will throw away, so the real merge later holds no surprises.

## What was rehearsed

| Item | Value |
|---|---|
| Target (Flow 1's branch) | `build/poc-24h` at `f0da486` ("POC1 P1-2: recorder runs on the real workcell ...") |
| Source (this branch) | `build/poc2-flow2` at `6e274bc` (68 commits; round 5: `6483e83`, 36) |
| Merge base | `f0da486`: Flow 1's branch had **no new commits** since this branch started from it |
| Flow 1's worktree | clean (no uncommitted files) when checked, read-only, at the start of round 5 and again at the Q11 rerun |
| Throwaway copy | `git worktree add --detach <session scratch>/merge-rehearsal build/poc-24h` (round 5: `/tmp/claude-1000/merge-rehearsal`) |
| Merge command | `git merge --no-commit --no-ff build/poc2-flow2` |

## Conflicts

**None.** Git said "Automatic merge went well; stopped before committing as requested". 176 files staged (12,991 lines added, 160 removed; round 5: 146 files, 11,085 / 142). The merged files are byte-for-byte the same as this branch (`git diff --cached build/poc2-flow2` was empty), because Flow 1's branch had not moved.

This holds only for `f0da486`. Flow 1 is still building. Once it commits again, these are the files both sides are likely to edit, and how to resolve each:

| File this branch edited | What this branch changed | How to resolve if Flow 1 also changed it |
|---|---|---|
| `Makefile` | `ROS_DOMAIN_ID` / `GZ_PARTITION` on `build-ws`, `sim`, `slam`, `localize`, `test` (one shared default 42 / `poc2-demo`), `make ids`, `quote`, `demo`, `demo-video` | Keep both: Flow 1's new targets or fixes, plus the two `-e` variables on every `docker run`. Then run `make -n sim slam localize test demo` and check each line shows both variables. |
| `ros2_ws/src/amr_bringup/launch/nav.launch.py` | Docking server (`use_docking`, default true); node list and parameter merge moved to `launch/nav_layout.py` | Take Flow 1's tuning (parameters, remaps) and re-apply it inside `nav_layout.py`; keep the docking node and its lifecycle entry. Then `pytest amr_tests/test_docking.py`. |
| `ros2_ws/src/amr_bringup/config/docking.yaml` | Real dock pose (map -5.95, 8.0) and `opennav_docking` keys | If Flow 1 moved the charger in the world, take Flow 1's pose and re-run `test_docking.py` (dock in free space) and `make quote` (charger drive time). |
| `launch/zone_geometry.py`, `amr_mission/mission_logic.py` | Read `POC_DECISIONS` (the variable docker-compose sets) | Keep the variable lookup; take any other Flow 1 change. |
| `amr_mission/setup.py`, `package.xml` | Declare pytest as the test runner | Keep; without it colcon finds 0 tests and fails the package. |
| `amr_vda5050/config.py` | `MQTT_HOST` / `MQTT_PORT` override the contract file | Keep; `tests/test_broker_env.py` pins it. |
| `amr_tests/CMakeLists.txt`, `test_nav_config.py`, `test_mission_logic.py` | New tests registered (`test_docking`), env tests | Keep both sides' tests; never drop one to settle a conflict. |
| `README.md` (Flow 1 edits it; this branch does not) | Nothing. But its line 57 test command is a plain `docker compose ... run --rm amr`, which is on ROS domain 0 while `make sim` / `make localize` are on 42 since this branch | At or after the merge, add `-e ROS_DOMAIN_ID=42 -e GZ_PARTITION=poc2-demo` to that line, as `README-ship-draft.md` row 4 does (`tests/test_ship_draft_commands.py` checks the draft only). |
| `projects/poc-shared/tests/test_vda5050_schema.py` | Q10: the last will is now CONNECTION_BROKEN, and the OFFLINE goodbye is checked | Keep this branch's assertions; take any other Flow 1 test. If Flow 1 asserts `connection_will() == "OFFLINE"` anywhere, change it to CONNECTION_BROKEN (official 3.0.0 connection.schema). |
| `amr_vda5050/mqtt_link.py`, `bridge.py`, `ros_node.py` | Q10: OFFLINE goodbye on stop; disconnect before loop_stop | Keep; `tests/test_mqtt_goodbye.py` pins it. |
| `launch/slam.launch.py` | Q10: EKF follows `use_sim_time` | Keep; `tests/test_launch_clock.py` pins it. |
| `tools/factory_quote.py`, `quote/factory-quote.md` | Q10: charger run covers all shifts | Keep; if Flow 1 changed the inputs, rebuild the page (`make quote`) and run `--check`. |
| `LEARNING.md`, `learn/algorithms/*.md` | Cards and coverage | Keep this branch's cards, then fix any card whose file Flow 1 changed (`check_learning_coverage.py` names them). |

Files only added by this branch (no conflict possible unless Flow 1 adds the same path): the quote tool and pages, demo scripts, factory world draft, lab sheets, `.github/workflows/poc2-tests.yml`, `poc-study/humanoid-intralogistics/research-open-items-2026-11-29.md`, and copies of `projects/p10-amr-quote` and `projects/p06x-charger-planner` (taken unchanged from `build/p10-amr-quote 340b73f` and `origin/build/p06x-charger-planner 7160af3`). If those two branches later reach `main` separately with different contents, git will report add/add conflicts there: take the newer branch's version and re-run their tests.

`projects/poc-shared/contracts/*` is untouched on this branch. Since Q10 the only `projects/poc-shared` change is `tests/test_vda5050_schema.py` (1 file, 6 lines added, 1 removed).

## Tests on the merged copy (the CI commands)

All run in the throwaway copy, on the PC, plain Python 3.12, no simulator, no ROS node.

| CI step | Result |
|---|---|
| `make check` (static checks) | exit 0 |
| Mission logic, Nav2 config, docking (`amr_mission/test`, `test_nav_config.py`, `test_docking.py`) | 61 passed, 2 skipped (round 5: 50) (both in `test_docking.py`: `nav2_simple_commander` and `POC_DECISIONS` exist only in the image; both ran and passed in job 14) |
| Quote, business case, demo dry runs, broker address, factory stations, MQTT goodbye, SLAM clock, ship-draft commands, `projects/p10-amr-quote` | 197 passed (round 5: 173) |
| `poc-shared/tests/test_vda5050_schema.py` (changed in Q10) | 20 passed |
| `make -n sim slam localize test demo` | 6 lines carry `ROS_DOMAIN_ID=42` (build-ws, sim, slam, localize, test, demo); 0 container lines without it |
| `harness.py check --full` in the copy | 0 new |
| `projects/p06x-charger-planner` (from its own folder) | 21 passed |
| `tools/factory_quote.py --check` (quote page up to date) | "up to date", exit 0 |
| colcon job in the image | run in job 14 (54 tests, 0 errors, 0 failures, 1 skipped) on an older commit; **not rerun for Q11** (no simulator or ROS container tonight). The Q6-Q10 ROS-side changes (`nav_layout.py`, `zone_geometry.py`, `slam.launch.py`, `amr_vda5050`) were checked only by the plain-Python tests above; rerun the colcon job before the real merge. |

## Command list for the real merge (later, only with Karthik's yes)

Run from Flow 1's worktree (`Robo/.claude/worktrees/poc-24h`), once Flow 1 has committed and stopped its simulator:

```bash
git status --porcelain                         # must print nothing
git merge --no-ff build/poc2-flow2             # resolve conflicts with the table above
cd projects/poc2-intralogistics-amr
make check
python3 -m pytest -q ros2_ws/src/amr_mission/test ros2_ws/src/amr_tests/test_nav_config.py ros2_ws/src/amr_tests/test_docking.py
python3 -m pytest -q tests/test_factory_quote.py tests/test_business_case.py tests/test_demo_scripts.py tests/test_broker_env.py tests/test_factory_stations.py tests/test_mqtt_goodbye.py tests/test_launch_clock.py tests/test_ship_draft_commands.py ../p10-amr-quote
(cd ../poc-shared && python3 -m pytest -q tests/test_vda5050_schema.py)
(cd ../p06x-charger-planner && python3 -m pytest -q)
python3 tools/factory_quote.py --check
make -n sim slam localize test demo            # every docker run shows ROS_DOMAIN_ID and GZ_PARTITION
# colcon job of .github/workflows/poc2-tests.yml in robo-poc2-amr:jazzy (see night-report-flow2.md, Round 5, job 14)
python3 ../../.harness/harness.py check --full # from inside the project; runs on the repo
```

Then the simulator gates Flow 1 owns (navigation test P2-3, docking in the sim) on the merged branch.

## Clean-up done

`git merge --abort` in the throwaway copy, then `git worktree remove` of `/tmp/claude-1000/merge-rehearsal`, as the round 5 brief asked. Q11: the same, `git merge --abort` then `git worktree remove --force <session scratch>/merge-rehearsal`; `git worktree list` no longer shows it, `build/poc-24h` is still `f0da486` and Flow 1's worktree still has 0 uncommitted files.
