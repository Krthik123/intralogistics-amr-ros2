# PC checks for POC2

Commands that need the PC (Docker daemon, Gazebo, colcon on ROS Jazzy). Run them from the repo root unless a line says otherwise. Append a new heading for each card; do not edit earlier entries.

## B4

Card B4 (Docker image, compose stack, warehouse world, sim launch). Checks run in the cloud sandbox are recorded in the card's commit message and the final report, not here.

1. Validate the shared compose file (no daemon needed):
   ```bash
   docker compose -f projects/poc-shared/docker-compose.yml config -q
   ```
2. Check the warehouse world and robot model with Gazebo Harmonic (needs `gz`, installed with `gz-harmonic`):
   ```bash
   gz sdf -k projects/poc2-intralogistics-amr/ros2_ws/src/amr_bringup/worlds/warehouse.sdf
   gz sdf -k projects/poc2-intralogistics-amr/ros2_ws/src/amr_bringup/models/amr/model.sdf
   ```
   Expected: each prints `Valid` (or the parser's error with the line number).
3. Build the image (needs the Docker daemon; 20 to 30 minutes the first time; check disk first with `df -h`, at least 15 GB free):
   ```bash
   docker compose -f projects/poc-shared/docker-compose.yml build amr
   ```
   Same thing with plain Docker: `docker build -t robo-poc2-amr:jazzy projects/poc2-intralogistics-amr/docker`
   Expected: the build ends with `naming to docker.io/library/robo-poc2-amr:jazzy`. A package-name error shows as `Unable to locate package <name>`: note it, do not guess a fix.
4. Static checks (no Docker):
   ```bash
   make -C projects/poc2-intralogistics-amr check
   ```
5. Build the ROS workspace inside the image:
   ```bash
   make -C projects/poc2-intralogistics-amr build-ws
   ```
6. Gate for block P2-1 (opens a Gazebo window; needs the desktop session):
   ```bash
   make -C projects/poc2-intralogistics-amr sim
   ```
   In a second terminal, while sim runs. Attach to the running sim container (a new `run` container may not discover its topics):
   ```bash
   SIM=$(docker ps -q --filter ancestor=robo-poc2-amr:jazzy | head -1)
   docker exec -it "$SIM" bash -c "source /opt/ros/jazzy/setup.bash && timeout 10 ros2 topic hz /scan; timeout 5 ros2 topic echo --once /scan | grep frame_id"
   docker exec -it "$SIM" bash -c "gz topic -l | grep -E 'scan|imu|odom|cmd_vel'"
   ```
   Expected: `/scan` at about 10 Hz; `frame_id` is `laser`; the Gazebo topic list shows the `/scan`, `/imu`, `/odom` and `/cmd_vel` names. If the frame is not `laser` or the Gazebo names differ, tell the Tutor: the bridge arguments in `sim.launch.py` must be changed to match.
   Then close the X11 access: `make -C projects/poc2-intralogistics-amr xhost-off`
7. Drive test: send a velocity command from the sim container and read the odometry (run after step 6, with `SIM` set as above):
   ```bash
   docker exec -it "$SIM" bash -c "source /opt/ros/jazzy/setup.bash && (timeout 4 ros2 topic pub -r 10 /cmd_vel geometry_msgs/msg/Twist '{linear: {x: 0.2}}' >/dev/null &) ; sleep 1; timeout 3 ros2 topic echo --once /odom | grep -A3 'position:'"
   ```
   Expected: the robot moves in Gazebo and the `x` position in `/odom` is larger than in an earlier read (run it twice to compare).
Append-only log of checks that need the PC (Docker, Gazebo, ROS 2 Jazzy). Each card adds its own heading.

## B11

Card B11 (Nav2 parameters, Collision Monitor, keepout and speed masks, launch and launch tests). Run these on the PC, in this order. Paths follow the compose file from card B4.

1. Checks that run anywhere (no ROS needed). From the repository root:
   ```bash
   python3 -m pytest projects/poc2-intralogistics-amr/ros2_ws/src/amr_tests/test_nav_config.py -q
   python3 projects/poc-shared/tools/check_learning_coverage.py
   ```
   Expected: `10 passed` and `learning coverage OK`.

2. Regenerate the masks after any change to decisions.yaml (no ROS needed):
   ```bash
   python3 projects/poc2-intralogistics-amr/ros2_ws/src/amr_bringup/maps/make_filter_masks.py
   ```
   Expected: `wrote keepout_mask and speed_mask: 400 x 400 px at 0.05 m, speed zone limit 30 percent`.

3. Build the two packages inside the POC2 container (ROS 2 Jazzy):
   ```bash
   docker compose -f projects/poc-shared/docker-compose.yml run --rm amr \
     bash -lc "cd /ws && colcon build --packages-select amr_bringup amr_tests --symlink-install"
   ```
   Needs `amr_bringup/package.xml` and its CMakeLists.txt from card B4 (not in B11's card). Without them, colcon cannot find amr_bringup.

4. Start the simulator, then the navigation stack (two terminals, inside the container):
   ```bash
   ros2 launch nav2_bringup tb4_simulation_launch.py headless:=True
   ros2 launch amr_bringup nav.launch.py use_sim_time:=true
   ```
   Gate: no node reports `failed` and every lifecycle manager reports the nodes active. Then check the parameters the plan depends on:
   ```bash
   ros2 param get /planner_server GridBased.plugin          # nav2_smac_planner::SmacPlanner2D
   ros2 param get /controller_server FollowPath.plugin      # nav2_mppi_controller::MPPIController
   ros2 param get /collision_monitor PolygonSlow.points     # 1.7 m reach for the default 1.5 m slow zone
   ```

5. Launch tests (the gate for P2-3, 10/10 goals and the stop). Stop the step-4 launch first; the test starts its own navigation stack:
   ```bash
   colcon test --packages-select amr_tests
   colcon test-result --verbose
   ```
   Expected: `test_spawn_scan_and_odometry`, `test_localize_map_to_base_link`, `test_reach_ten_goals` and `test_stop_for_obstacle` all pass. Before the gate, replace the placeholder `GOALS` in `amr_tests/test_navigation.py` with free aisle cells of the depot map, and `test_localize` needs AMCL or SLAM from P2-2 running.

6. Record the speeds for the P2-3 gate (logged, not asserted by the test): in a third terminal,
   ```bash
   ros2 topic echo /cmd_vel --field linear.x
   ```
   Expected: values near 0.12 m/s inside the slow zone and 0.0 inside the stop zone.

### Not verified in the cloud (fix on the PC if any fails)

- Nav2 Jazzy key names for Collision Monitor (`polygons`, `action_type`, `slowdown_ratio`, `observation_sources`), taken from search summaries, not the official page (docs.nav.ros.org is blocked from the cloud sandbox).
- Keepout and speed filter wiring: the speed mask in `raw` mode with background 100 and the speed topic `speed_limit`.
- MPPI keys `vy_max`, `ay_max`, `az_max`, and the critic names.
- Launch-level details: that `launch_ros` accepts the merged parameter file for every node, and the map server node names.
- The `front_wedge` zone shape has only the sandbox geometry test; the Collision Monitor has not run it.
# PC checks, POC2 intra-logistics AMR

Commands that need the PC (Docker daemon, ROS 2 Jazzy, Gazebo). Each card appends its own heading; nothing here is removed.

## B5

Card B5 builds the docking settings (`ros2_ws/src/amr_bringup/config/docking.yaml`) and the mission node (`ros2_ws/src/amr_mission/`). The mission state machine is tested in plain Python in the cloud (22 tests pass). The checks below need ROS 2 Jazzy on the PC.

Run from the repository root on the PC, after sourcing ROS 2 Jazzy (`source /opt/ros/jazzy/setup.bash`) or inside the POC2 image:

1. Build the mission package (must finish with no errors):

   ```bash
   cd projects/poc2-intralogistics-amr/ros2_ws
   colcon build --packages-select amr_mission --symlink-install
   source install/setup.bash
   ```

2. Run the state machine tests on the PC too (same result as in the cloud):

   ```bash
   python3 -m pytest projects/poc2-intralogistics-amr/ros2_ws/src/amr_mission/test -q
   ```

3. Check the docking file is accepted by the docking server. Start it with the file and look for "unknown parameter" or "failed to load" errors (none expected):

   ```bash
   ros2 run opennav_docking opennav_docking --ros-args --params-file projects/poc2-intralogistics-amr/ros2_ws/src/amr_bringup/config/docking.yaml
   ```

   If the node name or parameter names are rejected, correct docking.yaml and note the change in this file under B5.

4. Run the mission against the simulated robot (needs the P2-1 and P2-2 gates to have passed, and Nav2 active):

   ```bash
   ros2 run amr_mission mission --ros-args \
     -p mission_config:=projects/poc2-intralogistics-amr/ros2_ws/src/amr_mission/config/mission.yaml \
     -p docking_config:=projects/poc2-intralogistics-amr/ros2_ws/src/amr_bringup/config/docking.yaml
   ```

   Expected: five cycles (gate P2-4); each prints a report; each docked cycle prints a position error in metres. Exit code 0 means every cycle ended done.

Not yet run on the PC: steps 1, 3 and 4. Untested: the `opennav_docking` key names in docking.yaml, the `TaskResult` import from nav2_simple_commander, and the station and dock coordinates (placeholders until the depot map is saved).
# PC checks

Commands that need the PC (Docker, ROS 2 Jazzy, the simulator). Each card appends its own heading. Run them in order; each says what it proves and what the cloud run already showed.

## B6

Card B6 builds the VDA 5050 bridge (`ros2_ws/src/amr_vda5050`), the dashboard (`projects/poc-shared/dashboard`), the broker config (`projects/poc-shared/mosquitto/mosquitto.conf`) and the tests. The cloud run on 2026-11-05 covered everything that runs without ROS or Docker. The steps below are what is left for the PC.

**1. Python venv with the pinned packages** (Python 3.12, no ROS needed; the cloud run used the same pins):

```bash
cd ~/robo-/projects/poc-shared
python3.12 -m venv ~/venvs/poc-b6 && . ~/venvs/poc-b6/bin/activate
pip install -r dashboard/requirements-test.txt
```

Proves: the pins install. Cloud run: fastapi 0.162.0, uvicorn 0.54.0, paho-mqtt 2.2.0, PyYAML 6.0.3, jsonschema 4.26.0, httpx2 2.16.0, pytest 9.2.0 all installed.

**2. Schema and dashboard tests, no broker** (expected: 38 passed):

```bash
cd ~/robo-/projects/poc-shared
python -m pytest tests/test_vda5050_schema.py tests/test_dashboard.py -q
```

Proves: every built order, state, connection and instant-action reply validates against the official VDA 5050 3.0.0 schemas in `tests/data/vda5050-3.0.0/`, and the dashboard endpoints answer. Cloud run: 38 passed.

**3. Mosquitto broker in Docker** (the Docker daemon was not reachable in the cloud, so this has not run yet):

```bash
cd ~/robo-/projects/poc-shared
docker run -d --name poc-mosquitto -p 127.0.0.1:1883:1883 \
  -v "$PWD/mosquitto/mosquitto.conf:/mosquitto/config/mosquitto.conf:ro" eclipse-mosquitto:2
docker logs poc-mosquitto      # expect a line that says the listener on port 1883 is open
```

Proves: the config file loads in Mosquitto 2 and the broker listens on 127.0.0.1 only. If the log shows an error about `allow_anonymous`, the config is wrong for this image; report it.

**4. Round trip through the broker** (expected: 4 passed; without step 3 the file is skipped with a reason):

```bash
cd ~/robo-/projects/poc-shared
python -m pytest tests/test_broker_roundtrip.py -q
```

Proves: the bridge's MQTT link and the dashboard's MQTT feed exchange real messages: ONLINE is retained, an AMR order from the dashboard reaches the bridge, robot state reaches the dashboard, and a cancelOrder from a fleet client is read. Cloud run against the `amqtt` Python broker (not Mosquitto): 4 passed.

**5. Dashboard with uvicorn, against the broker** (needs step 3):

```bash
cd ~/robo-/projects/poc-shared
uvicorn dashboard.app:app --port 8000
# in a second terminal:
curl -s http://127.0.0.1:8000/api/status        # broker_connected should be true
```

Open http://127.0.0.1:8000 in the browser. Send one POC1 order and one AMR order. Expected: both answer 202. The robot panel says "no state yet" until step 7 runs. Cloud run: the server started, `GET /` returned 200, and `/api/status` answered with the broker not connected (no broker in the cloud).

**6. ROS package on Jazzy** (needs ROS 2 Jazzy, from the B4 Docker image or a host install):

```bash
cd ~/robo-/projects/poc2-intralogistics-amr/ros2_ws
source /opt/ros/jazzy/setup.bash
rosdep resolve python3-paho-mqtt     # the key in package.xml is unverified; fix package.xml if this fails
colcon build --packages-select amr_vda5050
source install/setup.bash
ros2 pkg executables amr_vda5050     # expect: amr_vda5050 vda_bridge
```

Proves: the package builds with ament_python and the `vda_bridge` command is installed where `ros2 run` looks. Not run in the cloud (no ROS there). The ROS node's logic was checked with stub ROS modules only, so this step is the first real run of `ros_node.py`. This package has no ROS tests yet.

**7. The bridge with the simulator** (needs B4 simulation and the B11 Nav2 params running):

```bash
# terminal 1: the simulator from card B4 (its command is in the B4 section of this file, once that card lands)
# terminal 2:
cd ~/robo-/projects/poc2-intralogistics-amr/ros2_ws && source install/setup.bash
ros2 run amr_vda5050 vda_bridge      # expect: "amr_vda5050 0.1.0 starting"
# terminal 3:
ros2 topic list | grep -E 'amcl_pose|battery_state'   # the two topics ros_node.py reads; rename in ros_node.py if absent
ros2 topic echo /amcl_pose --once
```

Then send an AMR order from the dashboard (step 5). Gate: the robot drives to station 1 and then station 2 in Gazebo, and the dashboard's robot panel shows the position change. Check the connection message: `ros2 topic echo` is not enough for MQTT, so open the dashboard `GET /api/status` and look for `robot_connection: "ONLINE"`.

**8. Links** (browser):

- Open the Foxglove link on the dashboard (`ws://localhost:8765` needs `foxglove_bridge` running in the simulator; the page link opens Foxglove Studio).
- Open the rerun link (`http://localhost:9090`) only after a rerun viewer is started; otherwise it shows a connection error, which is expected.

**Not covered by any cloud run:**

- The ROS rosdep key for paho-mqtt (step 6).
- The topic names `/amcl_pose` and `/battery_state` in the TurtleBot 4 simulation (step 7).
- The dashboard page drawn in a real browser (only the HTTP response was checked).
- Whether the Foxglove and rerun links open their tools (step 8).

## B8

Real-log converter: `tools/radish_to_bag.py`, tests in `tests/test_radish_to_bag.py`.

**Sandbox result (2026-11-05):** `python -m pytest tests/test_radish_to_bag.py -q` gave 9 passed (parsing, field checks, bag write and read-back with rosbags 0.11.9, message types). The real Intel log could not be fetched from the sandbox: the egress policy refused the Freiburg host (a 502 on CONNECT, recorded in the agent proxy status). So the real parse and the real bag write are still to run on the PC.

Install (no ROS needed for writing the bag):

```bash
cd projects/poc2-intralogistics-amr
python3 -m venv .venv && . .venv/bin/activate
pip install "rosbags==0.11.9" "numpy" "pyyaml" "pytest"
```

1. Tests: `python3 -m pytest tests/test_radish_to_bag.py -q` (expect 9 passed).
2. Download the Intel log and check its SHA-256 (the script prints it; record it here):
   ```bash
   python3 tools/radish_to_bag.py --download --output data/radish/intel_bag_smoke --limit 500
   ```
   First confirm the URL in `projects/poc-shared/contracts/decisions.yaml` (`radish_intel_log_url`) is live. If it is not, put the working URL there and say so in the PR notes. Check the log's PARAM lines against the constants in `tools/radish_to_bag.py` (beam count, field of view, 81.91 m maximum range).
3. Bag write on the whole log, then the bag must read back with ROS 2 (Jazzy in the Docker image):
   ```bash
   python3 tools/radish_to_bag.py --download --output data/radish/intel_bag
   ros2 bag info data/radish/intel_bag   # expect /scan sensor_msgs/msg/LaserScan and /odom nav_msgs/msg/Odometry
   ```
4. Replay check, with slam_toolbox in the P2-5 gate: `ros2 bag play data/radish/intel_bag --clock`.

Open on the PC: the licence line (Creative Commons Attribution, from the Radish site) must be quoted before the log appears in any public video.

## B9 (FIX-B9)

Checks that need the PC (Karthik runs them; the cloud sandbox has no Docker daemon and no desktop). Run from `projects/poc2-intralogistics-amr`. The Makefile is B4's; the targets below are the ones in its section.

1. `make build` - expect the image to build. Watch for "Unable to locate package": that is the unverified apt package list (plan gotcha 14); report the exact name.
2. `make test` - runs `colcon build` and `colcon test` for `amr_bringup` only. Expect "Summary: N packages finished" and `colcon test-result --verbose` with 0 errors and 0 failures. The mission and navigation tests are run with the command in `README.md` (section Test).
3. `xhost +local:docker` (or let `make sim` run it) then `make sim` - expect Gazebo with the AMR in the warehouse world. In a second terminal: `docker compose -f ../poc-shared/docker-compose.yml run --rm amr ros2 topic hz /scan` shows a steady rate. Close the windows, then run `make xhost-off`; `make sim` does not undo the X11 access itself.
4. After `build/poc-24h` is pushed, open the GitHub Actions run for `poc`: the `poc2` job (action-ros-ci in the `osrf/ros:jazzy-desktop-full-noble` container) should be green. Confirm that the tag `ros-tooling/action-ros-ci@v0.4` exists before the first run.
