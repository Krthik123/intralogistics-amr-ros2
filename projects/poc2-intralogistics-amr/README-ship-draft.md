# README draft for shipping POC2 (step 9) - proposal, not applied

Written by the night Flow 2 session on 2026-11-29; numbers refreshed at the end of the night (backlog Q22, about 06:20 IST). These sections are meant to replace or extend parts of `README.md` when step 9 (ship) starts. Nothing here changes behaviour.

**Final numbers tonight (2026-11-29):**

| Check | Result |
|---|---|
| PC Python, POC2 (`amr_mission/test`, `amr_tests/test_nav_config.py`, `tests/`) | 179 passed, 2 failed (`test_radish_to_bag.py` needs `rosbags`, not installed) |
| PC Python, `poc-shared` (`test_vda5050_schema.py`, `test_contracts.py`, `test_join_e2e.py`) | 60 passed (38 before the Q26 pause and Q27 conformance tests), 2 skipped, 1 failed: `test_coverage_passes_on_repo` trips only on the git-ignored, root-owned `ros2_ws/build`, `install`, `log` folders left by a local colcon run at 04:26 (not removed: no rm tonight) |
| PC Python, `test_dashboard.py`, `test_broker_roundtrip.py` | cannot load: no `fastapi`, no `paho` |
| Colcon in the image, CI job (last run, round 5) | 54 tests, 0 failures, 1 skipped |
| Fixes tonight | 3 Docker-only bugs (round 1), 5 from the bug hunt (Q6), CodeRabbit 36 findings: 29 fixed, 3 written down, 4 false alarms (24 of the 36 on the copied p10/p06x projects) |
| Open yeses | 7, on one page (the pause fix was done as Q26): `learn/MORNING-DECISIONS.md` |

Why a separate file: Flow 1 edits `README.md` tonight on branch `build/poc-24h`; a draft here avoids a merge conflict. Karthik decides which parts go in.

---

## Proposed section: Start in one command

The full demo needs five processes (sim, localization, Nav2, VDA 5050 bridge, dashboard). Since round 2 there is one target, **written, not run**:

```bash
make demo-dry-run   # prints every command, starts nothing (tested: tests/test_demo_scripts.py)
make demo           # tools/demo.sh; preflight refuses to start until the step 6 gaps below are closed
```

The diagram below is the shape the round-1 proposal drew; `tools/demo.sh` starts the same pieces as separate containers instead of one `demo.launch.py` (that file was never written):

```mermaid
flowchart LR
    A[make demo] --> B[make build-ws]
    B --> C[compose up broker]
    C --> D[demo.launch.py in the amr container]
    D --> E[sim + EKF + AMCL on warehouse map]
    D --> F[Nav2 + Collision Monitor]
    D --> G[vda_bridge]
    A --> H[uvicorn dashboard on 127.0.0.1:8000]
    G -->|MQTT| C
    H -->|MQTT| C
```

- Before it can run, two gaps must close (see "What is not real yet" below): the image needs paho-mqtt 2.x (pip `paho-mqtt==2.2.0`; Ubuntu's apt package is 1.6.1), and the dashboard needs a Python environment with FastAPI. Both are item 4 of `learn/MORNING-DECISIONS.md`. Nav2 has also not yet passed gate P2-3 on the PC.
- The round-1 broker-host blocker is fixed (c7025c2): `MQTT_HOST` / `MQTT_PORT` override `mqtt_topics.json`, 18 tests in `tests/test_broker_env.py`.
- Still worth adding later: a launch test that checks `/scan`, `/amcl_pose`, the Nav2 lifecycle nodes and the bridge's `connection` message all appear within 120 s.

## Proposed section: How to run each demo

Run from `projects/poc2-intralogistics-amr` unless a line says otherwise. Status is as of 2026-11-29.

| Demo | Command | What you should see | Status |
|---|---|---|---|
| 1. Robot in the warehouse | `make sim` | Gazebo with the AMR; `ros2 topic hz /scan` about 10 Hz | Run on the PC (scan 10.04 Hz) |
| 2. Build the map (SLAM) | `make sim`, then `make slam`, then `tools/map_drive.py` in the container (command at the top of that file) | The map grows in RViz; robot ends within a few cm of its start | Run on the PC, gate P2-2 passed (walls and 6 shelves, back within 4 cm) |
| 3. Localize on the saved map | `make sim`, then `make localize` | AMCL pose settles on the map; `map -> odom -> base_link` in `tf2_echo` | Frame tree checked live 2026-11-27 |
| 4. Drive to goals and stop for an obstacle | First `make sim` and `make localize` (the test starts only `nav.launch.py`; the simulator and localization must already run), then in a third terminal `docker compose -f ../poc-shared/docker-compose.yml run --rm -e ROS_DOMAIN_ID=42 -e GZ_PARTITION=poc2-demo amr bash -c "cd /ros2_ws && source /opt/ros/jazzy/setup.bash && colcon build --symlink-install && colcon test --packages-select amr_tests && colcon test-result --verbose"` (the same domain and partition `make sim` and `make localize` use; a plain `compose run` is on domain 0 and sees no robot) | 10 of 10 goals; speed near 0.12 m/s in the slow zone, 0 in the stop zone | Built, not yet run on the PC (gate P2-3, Flow 1 step 3) |
| 5. Five missions with docking | `ros2 run amr_mission mission --ros-args -p mission_config:=... -p docking_config:=...` (full line in `PC_CHECKS.md`, B5) | Five cycle reports, each with the docking error in metres | Built, not run on the PC (gate P2-4). The docking server now starts with Nav2 (`use_docking`, round 4). Docking speed cap + collision check (option A) wait on branch `build/poc2-docking-optiona`, item 1 of `learn/MORNING-DECISIONS.md` |
| 6. Fleet order from the dashboard | broker up, `uvicorn dashboard.app:app --port 8000` in `projects/poc-shared`, `ros2 run amr_vda5050 vda_bridge` in the container (step by step: `learn/STEP6-LIVE-CHECKLIST.md`) | Order answered 202; robot drives the stations; robot panel moves | Test-only: the order → MQTT → bridge → mission goal chain passes with an in-memory fake broker against the official VDA 5050 3.0.0 schemas (`tests/test_vda5050_e2e.py`). Not run live; blocked by paho-mqtt 2.x missing from the image |
| 7. Real lidar log through SLAM | `python3 tools/radish_to_bag.py --download --output data/radish/intel_bag`, then `ros2 bag play data/radish/intel_bag --clock` with SLAM, plus a static `base_link -> laser` transform (the bag has no /tf; card `tools__radish_to_bag.py.md`, section 5) | A map of the Intel Research Lab | Not run; needs `rosbags` and the 16.4 MB download (item 5 of `learn/MORNING-DECISIONS.md`) |

Tests that need no simulator (one line each):

```bash
# PC Python, from the repo root
python3 -m pytest projects/poc2-intralogistics-amr/ros2_ws/src/amr_mission/test projects/poc2-intralogistics-amr/ros2_ws/src/amr_tests/test_nav_config.py projects/poc2-intralogistics-amr/tests -q
cd projects/poc-shared && python3 -m pytest tests/test_vda5050_schema.py tests/test_contracts.py tests/test_join_e2e.py -q
# Inside the ROS image (all four packages, launch test excluded)
colcon test --packages-select amr_bringup amr_mission amr_vda5050 amr_tests --ctest-args -E test_navigation
```

## Proposed replacement: What is not real yet

Keep the current list in `README.md` and add these, all found or confirmed on 2026-11-29 (rechecked at the end of the night):

- **Navigation, missions, docking and the fleet link have never run end to end.** Each piece has tests that pass without the simulator; the simulator gates P2-3 (10/10 goals, obstacle stop), P2-4 (5 missions, docking) and step 6 (dashboard order moves the robot) are still open.
- **The Docker image cannot run the VDA 5050 bridge yet.** `docker/Dockerfile` installs no paho-mqtt, so `vda_bridge` fails at import inside the container. Ubuntu noble's apt `python3-paho-mqtt` is 1.6.1, which lacks `CallbackAPIVersion`, so the fix is pip `paho-mqtt==2.2.0` (A1 in `learn/STEP6-LIVE-CHECKLIST.md`).
- **VDA 5050 is partial**: the 4 core messages pass the official 3.0.0 schemas, but there is no factsheet or visualization message, and edge speed limits, deviations and node actions are not obeyed, and every topic is sent at QoS 1 where the standard asks QoS 0 for order, instantActions and state (gaps G1-G10 in `learn/VDA5050-CONFORMANCE.md`; why each part was chosen: `learn/WHY-THESE-CHOICES.md`).
- **Docking skips the slow/stop zones**: Nav2's docking server sends speed commands that the Collision Monitor zones do not filter (`learn/DECISION-docking-safety.md`; option A is ready, not merged).
- **No battery is simulated.** Nothing publishes `/battery_state`; the bridge reports the warning `batteryUnknown` in every state message.
- **The dashboard and the MQTT round-trip tests need a Python environment** with FastAPI and paho-mqtt (pins in `projects/poc-shared/dashboard/requirements-test.txt`); the PC's system Python has neither.
- **The navigation test goals are placeholders** until replaced with free aisle cells from the saved map (`amr_tests/test_navigation.py`, `GOALS`).
- **Station and dock coordinates are placeholders** in `amr_mission/config/mission.yaml` and `amr_bringup/config/docking.yaml` until checked against the saved map.
- **The factory version (step 4) is a draft**: a factory world that keeps the saved map valid exists (round 3), not yet run in the simulator.
- **The quote (step 7) is joined but uses assumed prices**: `make quote` writes `quote/factory-quote.md` from p10 + p06x; 33 of its 39 inputs are assumed. The business case (54 scenarios) pays back within 36 months only at the official upper-bound pay with 3 shifts, 7 days and a 40 % cheaper robot (29-35 months).
