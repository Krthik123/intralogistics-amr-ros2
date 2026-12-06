# POC2 - Factory parts-moving robot (simulated AMR)

A simulated autonomous mobile robot (AMR: an industrial robot that drives itself) moves parts in a 31 x 16 m machine
hall: raw-material racks to the conveyor, CNC machines and the press to two assembly lines. Workers walk and a forklift
drives in the same hall. A fleet order in the VDA 5050 standard (the German automotive-industry standard for talking to
mobile robots, version 3.0.0) starts each job from a web dashboard, and the robot reports its state back. It slows and
stops for obstacles, docks on its charger, and a quote tool turns its measured speed into "how many robots, in rupees".

Status (2026-12-04): **every result in the table below was run live on the PC** (Ubuntu 24.04, ROS 2 Jazzy and
Gazebo Harmonic in Docker). Not run: anything in "What is not real yet".

## Start in one command

```bash
cd projects/poc2-intralogistics-amr
make build                         # once: the Docker image (ROS 2 Jazzy, Gazebo Harmonic, Nav2, slam_toolbox)
bash tools/fetch_fuel_models.sh    # once: the hall's 3D models, about 150 MB, git-ignored
python3 -m venv ~/.venvs/poc2-dashboard && ~/.venvs/poc2-dashboard/bin/pip install -r ../poc-shared/dashboard/requirements.txt  # once
make demo                          # Gazebo + localization + Nav2 + VDA 5050 bridge + dashboard; Ctrl-C stops all
```

Then open http://127.0.0.1:8000 and send an order, or from a terminal:

```bash
curl -X POST 127.0.0.1:8000/api/amr/orders -H 'content-type: application/json' \
  -d '{"stations":[{"x":-12.75,"y":-2.65,"theta":1.5708},{"x":-3.25,"y":-1.5,"theta":0.0}]}'   # rm_1 -> conv_in
```

Live 2026-12-04: one `make demo`, then this order; the robot drove to rm_1 (0.08 m from the goal) and conv_in
(0.25 m) in about 75 s, and the dashboard showed it moving. `make demo-dry-run` prints every command without starting
anything. If `xhost` says "unable to open display", your shell's `XAUTHORITY` is from an older login: point it at the
current `/run/user/$UID/.mutter-Xwaylandauth.*` file.

```
 browser ──HTTP──▶ dashboard (FastAPI, PC) ──MQTT order──▶ broker ──▶ VDA 5050 bridge ──goals──▶ Nav2
                            ▲                                                ▲                     │ cmd_vel
                            └───────────── state every 1 s ◀─────────────────┘ AMCL pose      Collision Monitor
                                                                                                   ▼
                                                                                     Gazebo: robot, 2 lidars, IMU
```

Full diagram: `learn/SYSTEM-DIAGRAM.md`.

## Results (all live on the PC)

| What | Result | Where it is recorded |
| --- | --- | --- |
| SLAM in simulation | Map within 0.12 m of the Gazebo truth after a 40 m loop; the wheels alone drifted 1.7 m | plan findings, block 3 |
| Navigation | 10/10 goals in the warehouse, then 10/10 plant goals with workers and the forklift moving | commits 5ab3304, 1829af7 |
| Obstacle stop | Slowed to 0.12 m/s at about 1.3 m, stopped 0.48-0.49 m from the obstacle (zone 0.50 m) | commits 5ab3304, cc63984 |
| Parts flow | 6/6 factory stations, 0.04-0.18 m from each | block 6 |
| 5 unattended missions with docking | 5/5 cycles, every goal first try, docked 0.024-0.070 m from the dock pose | commit 4d39489 |
| Fleet order (VDA 5050 over MQTT) | Dashboard order drove rm_1 -> conv_in, state came back | commits e7f8db4, 19f33d1 |
| Measured speed | 0.21 m/s average over 8 parts-flow legs (42 % of the 0.5 m/s limit); 8/10 legs first try | `quote/measured-speed-2026-12-03.md` |
| Quote | 3 robots + 1 charger, Rs 76.5 lakh; payback 1,830 months at minimum wage (no scenario under 36 months) | `quote/factory-quote.md` |
| Real lidar log | The same SLAM, unchanged, mapped the Intel Research Lab (2003 log, 45 min) | `learn/real-log/README.md` |

## What is not real yet

- **The robot, the hall, the workers and the forklift are simulated.** The robot is a MiR-style model written for
  this POC (0.90 x 0.60 m, two corner lidars; `models/amr/model.sdf`). No real robot, factory or charger was used.
- **Safety is a software demo.** The slow and stop zones are our numbers, shown in simulation. The Collision Monitor
  is not a certified safety function; nothing here meets ISO 3691-4, and it must not be used near people.
- **Docking skips the slow/stop zones.** Nav2's docking server drives the last 0.7 m with its own collision check,
  not the Collision Monitor zones (`learn/DECISION-docking-safety.md`; option A is on a branch, not merged).
- **Localization fails sometimes.** 2 of 10 timed legs failed: AMCL jumped 2.4 m along the conveyor (a row of
  identical blocks), and a small pose offset closed the 2.7 m rack aisle to the planner. Mission retries cover it;
  the tuning is not done. Heading error at stations is 8-12 degrees.
- **No battery is simulated.** Nothing publishes `/battery_state`; every state message carries the warning
  `batteryUnknown`, and the dashboard's position updates only when AMCL does (it can be up to about 0.3 m stale).
- **VDA 5050 is partial.** The 4 core messages pass the official 3.0.0 schemas; there is no factsheet or
  visualization message, edge speed limits and allowed deviations are ignored, and pick/drop node actions are refused
  (gaps G1-G10 in `learn/VDA5050-CONFORMANCE.md`). It is our own thin bridge, not a fleet manager.
- **The quote's prices are assumed.** Robot price, charger price, wages and service cost are cited assumptions,
  not supplier quotes; only the speed is measured. The fleet simulator pairs any pick with any drop, not only the 5
  real parts flows.
- **The real-log map bends.** The Intel lab's straight side corridors come out curved; the cause is not found
  (suspects in `learn/real-log/README.md`). Its licence credit must be quoted before the map is in a public video.
- **One robot only.** No traffic control between robots; the quote's 3-robot fleet exists only in the fleet simulator.

## Test

```bash
make test                                          # colcon build + test of amr_bringup, inside the image
python3 -m pytest tests -q                         # 186 pass with the system Python (2026-12-04); the 2 bag tests need rosbags:
.venv/bin/python -m pytest tests/test_radish_to_bag.py -q   # 13 pass (.venv: rosbags 0.11.9, numpy, pyyaml, pytest)
docker compose -f ../poc-shared/docker-compose.yml run --rm -e ROS_DOMAIN_ID=42 -e GZ_PARTITION=poc2-demo amr \
  bash -c "cd /ros2_ws && source /opt/ros/jazzy/setup.bash && colcon build --symlink-install && colcon test --packages-select amr_mission amr_tests && colcon test-result --verbose"
```

The navigation launch test (`amr_tests`) needs `make sim` and `make localize` running on the same domain (42) and
partition (`poc2-demo`). CI (`.github/workflows/poc.yml`, job `poc2`) builds every package and runs every test except
this one, because CI starts no simulator.

## Other commands

| Command | What it does |
| --- | --- |
| `make sim [WORLD=plant\|factory\|warehouse]` | Gazebo only (default: the plant) |
| `make slam` / `make localize` | Build a map / localize on the saved one (run after `make sim`) |
| `make quote` | Rebuild `quote/factory-quote.md` from `quote/factory_inputs.yaml` |
| `make demo-video` | Record the demo with ffmpeg (Wayland caution at the top of `tools/record_demo_video.sh`) |
| `make xhost-off` | Remove the container's access to your screen |
| `python3 tools/radish_to_bag.py --download --output data/radish/intel_bag` | Real log to a ROS 2 bag (needs `rosbags` in `.venv`) |

## Words used here

- **ROS 2**: open-source robot software framework; programs are "nodes" that talk over named "topics".
- **Nav2**: the ROS 2 navigation stack: costmaps, a planner, a controller, recovery behaviours.
- **AMCL / EKF / SLAM**: AMCL estimates where the robot is on a saved map; the EKF blends wheels and IMU into a smooth
  pose; SLAM builds the map and localizes at the same time.
- **Collision Monitor**: a Nav2 layer between the controller and the wheels that slows or stops the robot near obstacles.
- **VDA 5050**: the fleet-control message standard; orders, states and instant actions travel as JSON over MQTT.

Where to start reading: `LEARNING.md`. Study cards: `learn/algorithms/`.
