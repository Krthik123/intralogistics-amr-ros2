# Night report, Flow 2 (2026-11-29)

Branch `build/poc2-flow2` (worktree `Robo/.claude/worktrees/poc2-flow2`). Nothing pushed or merged. Opus wrote and reviewed everything directly (no worker), as the brief approved.

## Summary

- **What changed:** (B) every POC2 file now maps to a card: 5 new cards, 3 stale cards fixed, `learn/COVERAGE.md`. (C) 3 real bugs fixed, each with a test: the mission tests never ran under colcon, and inside Docker the zone helper and the mission node could not find `decisions.yaml`. Added a README draft for shipping. (D) a humanoid desk research file answering all 5 items with official quotes.
- **How verified:** the card checker `check_learning_coverage.py` reports OK on 88 files. Harness `check --full`: 0 new. Inside the ROS image, colcon tests went from **4 failed + 1 package with 0 tests** to **35 tests, 0 failures, 1 skipped**. PC Python: 78 passed before, 80 after (2 new tests). The new tests fail on the old code (checked). CodeRabbit reviewed the changes and found 3 real issues; all 3 are fixed.
- **What's left:** 4 PC-Python test files cannot run without packages that are not installed (rosbags, paho-mqtt, fastapi, amqtt), and installs were not allowed tonight. The Docker image lacks `python3-paho-mqtt`, which blocks step 6. The open questions are at the end.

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
