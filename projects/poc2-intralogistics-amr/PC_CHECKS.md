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
