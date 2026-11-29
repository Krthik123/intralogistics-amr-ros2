# Step 6 live-run checklist: dashboard order -> MQTT -> VDA 5050 bridge -> Nav2

**Written 2026-11-29 by night Flow 2 (backlog Q18). Nothing here was run.** Use it after Karthik says yes to the two
installs (Part A). Each step gives the exact command, what you should see, and how to tell pass from fail. Run from
`projects/poc2-intralogistics-amr/` unless a step says otherwise.

```
 PC browser/curl          PC (venv)              Docker: broker         Docker: amr container (domain 42, partition poc2-demo)
 POST /api/amr/orders --> dashboard (uvicorn) --> mosquitto :1883 --> vda_bridge --> Nav2 --> Gazebo robot
                          <-- /api/status <------- state every 1 s <-- vda_bridge <-- Nav2 result
```

## Finding first: the Dockerfile fix in the notes would build and then crash

Every note so far (`learn/FLOW1-ADOPT.md` 40, `learn/RESTUDY-steps-6-9.md` 43) says "add `python3-paho-mqtt` to
`docker/Dockerfile`". That apt package is **too old**:

- packages.ubuntu.com, read 2026-11-29: "noble (24.04LTS) (python): MQTT client class (Python 3) [ universe ]
  **1.6.1-1**"; resolute (26.04) has 2.1.0-1. The image is `osrf/ros:jazzy-desktop-full-noble`, so apt gives 1.6.1.
- The code needs paho 2.x: `mqtt_link.py` 35 and `poc-shared/dashboard/mqtt_feed.py` 33 call
  `mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, ...)`, and `mqtt_link.py` 65 uses `reason_code.is_failure`.
  `CallbackAPIVersion` arrived in paho 2.0, so with 1.6.1 the bridge stops at start-up with
  `AttributeError: module 'paho.mqtt.client' has no attribute 'CallbackAPIVersion'` (expected, not run).
- `tools/demo.sh` 99 would **not** catch it: it checks only `import paho.mqtt`, which 1.6.1 passes.
- The pin is `poc-shared/dashboard/requirements.txt`: `paho-mqtt==2.2.0`.

So the image needs paho-mqtt 2.2.0 from pip, not from apt (Part A1). The demo preflight should also check the version:
proposal A3. This is Karthik's call; nothing is changed tonight.

## Part A: the two installs (need Karthik's yes; not done)

### A1. Rebuild the robot image with paho-mqtt 2.2.0 (proposal, Dockerfile not edited)

Current `docker/Dockerfile` 25-34 installs the ROS packages and `python3-yaml`. Proposed: one more layer after it.

```dockerfile
# VDA 5050 bridge (amr_vda5050): paho-mqtt 2.x, same pin as poc-shared/dashboard/requirements.txt.
# Not apt python3-paho-mqtt: noble ships 1.6.1, which lacks CallbackAPIVersion (packages.ubuntu.com, 2026-11-29).
RUN apt-get update && apt-get install -y --no-install-recommends python3-pip && \
    pip3 install --no-cache-dir --break-system-packages paho-mqtt==2.2.0 && \
    apt-get clean && rm -rf /var/lib/apt/lists/*
```

`--break-system-packages` is needed because Ubuntu 24.04 marks its Python as externally managed (PEP 668); inside a
throwaway image that is the usual route. Whether `python3-pip` is already in the base image is unchecked: the apt
line installs it if missing.

```bash
make build                    # = docker compose -f ../poc-shared/docker-compose.yml build amr
```

| Check | Pass | Fail |
|---|---|---|
| build ends | `Image robo-poc2-amr:jazzy Built` (or `naming to docker.io/library/robo-poc2-amr:jazzy`) | a red `ERROR [amr n/n] RUN ...` line: read the step above it |
| `docker run --rm --network none robo-poc2-amr:jazzy python3 -c "import paho.mqtt.client as m; print(m.CallbackAPIVersion.VERSION2)"` | `CallbackAPIVersion.VERSION2` | `AttributeError ... CallbackAPIVersion` = 1.x got in (apt), redo A1 |

Disk: the rebuild adds a few MB (one pip package); Docker keeps the old image layers until pruned. Ask before pruning.

### A2. Dashboard Python on the PC (venv, needs yes)

The dashboard runs on the PC, not in Docker (`tools/demo.sh` 158), and the PC Python has none of fastapi, uvicorn
or paho (`demo.sh` 101 checks). Use a venv so the system Python stays untouched:

```bash
python3 -m venv ~/.venvs/poc2-dashboard
~/.venvs/poc2-dashboard/bin/pip install -r ../poc-shared/dashboard/requirements.txt
source ~/.venvs/poc2-dashboard/bin/activate        # every terminal that runs the dashboard or make demo
python3 -c "import fastapi, uvicorn, paho.mqtt.client as m; print(m.CallbackAPIVersion.VERSION2)"
```

Pass: the last line prints `CallbackAPIVersion.VERSION2`. Fail: `ModuleNotFoundError` = the venv is not active in
this terminal.

### A3. Proposal (not applied): preflight checks the paho version

`tools/demo.sh` 99, current:

```bash
  docker run --rm --network none "$IMAGE" python3 -c "import paho.mqtt" 2>/dev/null \
```

proposed:

```bash
  docker run --rm --network none "$IMAGE" python3 -c "from paho.mqtt.client import CallbackAPIVersion" 2>/dev/null \
```

and the same change in line 101 for the PC (`import fastapi, uvicorn; from paho.mqtt.client import CallbackAPIVersion`),
with a test in `tests/test_demo_scripts.py` that the text checks `CallbackAPIVersion`.

## Part B: the live run, step by step (NOT RUN)

Two ways. **B-quick** is `make demo` (one command, used for the video). **B-steps** below starts each piece in its own
terminal, so a failure shows which piece broke. Do B-steps the first time.

Every terminal first:

```bash
cd ~/projects/Robo/projects/poc2-intralogistics-amr      # or this worktree
export ROS_DOMAIN_ID=42 GZ_PARTITION=poc2-demo
COMPOSE="docker compose -p robo-poc -f ../poc-shared/docker-compose.yml"
ROS="cd /ros2_ws && source /opt/ros/jazzy/setup.bash && source install/setup.bash"
amr() { $COMPOSE run --rm -e ROS_DOMAIN_ID=$ROS_DOMAIN_ID -e GZ_PARTITION=$GZ_PARTITION "${@:2}" amr bash -c "$1"; }
```

### B0. Nothing else is running

```bash
docker ps --format '{{.Names}}'          # must show no poc2-stack-* and no robo-poc-amr-run-* container
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8000/   # must print 000 (nothing on port 8000)
```

Fail: stop the old container (`docker stop <name>`) or the old dashboard first. Why: a forgotten `make sim` with the
same IDs joins this run's ROS network (`demo.sh` 89-94).

### B1. Build the workspace

```bash
make build-ws ROS_DOMAIN_ID=$ROS_DOMAIN_ID GZ_PARTITION=$GZ_PARTITION
```

Pass: `Summary: N packages finished` with no `failed`. The list must include `amr_vda5050`, `amr_bringup`,
`amr_mission`. Fail: `Failed <<< <package>`: read the lines above it.

### B2. Broker

```bash
$COMPOSE up -d broker
$COMPOSE logs broker | tail -3
```

Pass: `mosquitto version 2.x running` and `Opening ipv4 listen socket on port 1883`. Fail: `address already in use`
means another broker owns 1883 (`ss -ltnp | grep 1883`).

Terminal W (watch every VDA 5050 message, keep it open; uses the broker container's own client):

```bash
$COMPOSE exec broker mosquitto_sub -h 127.0.0.1 -t 'uagv/v3/OmniSortLab/amr-01/#' -v
```

Nothing appears yet (no bridge). If the retained `connection` message of an earlier run appears, check its
`connectionState`: `OFFLINE` = that run ended cleanly, `CONNECTION_BROKEN` = it crashed.

### B3. Simulator (terminal 1)

```bash
xhost +local:docker
amr "$ROS && ros2 launch amr_bringup sim.launch.py"
```

Pass: the Gazebo window opens with the warehouse hall and the robot. In another terminal:
`amr "$ROS && timeout 5 ros2 topic hz /scan"` prints about `average rate: 10.0` (live 2026-11-08: 10.04 Hz).
Fail: no window = X11 (`echo $DISPLAY`, `xhost`); `/scan` silent = check that the `amr` call carries both isolation
values (it does through the helper).

### B4. Localization (terminal 2)

```bash
amr "$ROS && ros2 launch amr_bringup localize.launch.py"
```

Pass: AMCL logs that it received the map (the saved `maps/warehouse.yaml`; exact wording unchecked) and then
starts publishing; `amr "$ROS && ros2 run tf2_ros tf2_echo map base_link"` prints a
transform. Fail: `Timed out waiting for transform from base_link to map` that never stops = no initial pose or no
`/scan` (go back to B3).

AMCL needs a starting pose: `localize.launch.py` uses the stock `nav2_bringup/params/nav2_params.yaml`, and the
copy in the image has no `set_initial_pose` line (checked 2026-11-29 with `docker run --rm robo-poc2-amr:jazzy grep`),
so AMCL waits for one. Send it once, after AMCL is active:

```bash
amr "$ROS && ros2 topic pub --once /initialpose geometry_msgs/msg/PoseWithCovarianceStamped \
  '{header: {frame_id: map}, pose: {pose: {position: {x: 0.0, y: 0.0}, orientation: {w: 1.0}}}}'"
```

`(0, 0)` assumes the saved map was made with SLAM starting where the robot spawns (`sim.launch.py` 34 spawns it at
Gazebo (0.0, -4.0)); unchecked. If the scan in RViz does not line up with the map walls, use RViz's
"2D Pose Estimate" button on the robot's real spot instead.

### B5. Nav2 (terminal 3)

```bash
amr "$ROS && ros2 launch amr_bringup nav.launch.py"
```

Pass: the lifecycle manager logs `Managed nodes are active` (wording may differ by Nav2 version; the meaning is "all
nodes active"). Then `amr "$ROS && ros2 lifecycle get /bt_navigator"` prints `active [3]`. Fail: `Failed to bring up
all requested nodes` = read the first ERROR above it (often a missing transform: B4 not ready).

### B6. Bridge (terminal 4)

```bash
amr "$ROS && ros2 run amr_vda5050 vda_bridge" -e POC_SHARED_DIR=/
```

`POC_SHARED_DIR=/` makes the bridge find `/contracts` (compose mounts `poc-shared/contracts` there, line 30).

Pass, in this terminal: `amr_vda5050 <version> starting` (`ros_node.py` main). In terminal W, at once:

```
uagv/v3/OmniSortLab/amr-01/connection {"headerId": ..., "connectionState": "ONLINE", ...}
uagv/v3/OmniSortLab/amr-01/state {"orderId": "", ..., "driving": false, ...}     <- again every 1.0 s
```

(`state_interval_s: 1.0`, `poc-shared/contracts/decisions.yaml` 119.)
Fail:
- `AttributeError ... CallbackAPIVersion` = paho 1.x in the image (redo A1).
- `ModuleNotFoundError: No module named 'paho'` = image not rebuilt.
- `ConnectionRefusedError` = the bridge is looking for the broker in its own container: `MQTT_HOST=broker` missing
  (`docker-compose.yml` 24).
- `FileNotFoundError: projects/poc-shared/contracts not found; set POC_SHARED_DIR` = `POC_SHARED_DIR=/` left out
  (`config.py` 59).

### B7. Dashboard (terminal 5, on the PC)

```bash
source ~/.venvs/poc2-dashboard/bin/activate
cd ../poc-shared && python3 -m uvicorn dashboard.app:app --host 127.0.0.1 --port 8000
```

Pass: `Uvicorn running on http://127.0.0.1:8000`. Then:

```bash
curl -s http://127.0.0.1:8000/api/status
```

Pass: `"broker_connected": true`, `"robot_connection": "ONLINE"`, and `"robot"` with a position near the start pose.
Fail: `broker_connected: false` = the dashboard reads `MQTT_HOST` too (same `config.py` 91 rule); on the PC leave it unset so it uses
`127.0.0.1` from `mqtt_topics.json` (the broker port is published on the PC's loopback, compose line 11).

### B8. Send one order (the step 6 gate)

The warehouse mission's two stations (`amr_mission/config/mission.yaml`, the same body `record_demo_video.sh` sends):

```bash
curl -s -w '\nHTTP %{http_code}\n' -X POST http://127.0.0.1:8000/api/amr/orders -H 'Content-Type: application/json' \
  -d '{"stations": [{"x": 2.0, "y": 0.0, "theta": 0.0}, {"x": -2.0, "y": 1.5, "theta": 3.14159}]}'
```

Expected, in order:

| Where | What you see | Pass means |
|---|---|---|
| curl | HTTP 202 and the order JSON (`orderId` a UUID, `orderUpdateId` 0, 2 nodes, 1 edge) | dashboard built a valid order |
| terminal W | `.../order {...}` with the same `orderId` | it reached the broker |
| terminal W, state | `orderId` = that UUID, `driving: true`, `nodeStates` lists the stations not yet reached | bridge accepted it, sent the first goal |
| Gazebo | the robot drives to (2.0, 0.0), then to (-2.0, 1.5) | Nav2 executed the goals |
| terminal W, state | `lastNodeId` moves to each station in turn; at the end `nodeStates: []`, `driving: false`, `errors` = only the `batteryUnknown` warning | order finished |
| `/api/status` | the same final state: only `batteryUnknown` in `errors`, `action_status: []` (orders carry no actions yet) | dashboard sees the robot |

**Gate passes** when the order finishes with no error other than the `batteryUnknown` warning (no battery is
simulated, so `ros_node.py` 28 reports it in every state; `tests/test_vda5050_e2e.py` 419 expects exactly that one)
and no `orderError` or `navigationError`, and the robot is at the last station (check its pose in
`/api/status` within about 0.25 m, `xy_goal_tolerance` in `nav2_params.yaml` 62).

Fail cases:
- State shows `errors: [{"errorType": "orderError", ...}]` at once = the bridge refused the order: read
  `errorDescription` (lab 6.1 and 6.2 give the two common texts).
- `driving: true` but the robot never moves = Nav2 not active (back to B5) or the goal is in a keepout zone.
- An error with `navigationError` after some time = Nav2 gave up on a goal (`on_goal_failed`, `ros_node.py`):
  look at terminal 3 for the planner or controller error.

### B9. Stop cleanly and check the goodbye

Ctrl-C in terminal 4 (bridge). Terminal W shows `.../connection {"connectionState": "OFFLINE", ...}` within 2 s
(`mqtt_link.py` 19 `GOODBYE_TIMEOUT_S = 2.0`). Pass: `OFFLINE`. If you instead `docker kill` the container,
the broker publishes the last will: `CONNECTION_BROKEN` (`bridge.py` 56-62); that is the crash path, and both are
correct.

Then Ctrl-C terminals 5, 3, 2, 1; `$COMPOSE stop broker`; `xhost -local:docker`.

## Part C: B-quick, one command (after B passed once)

```bash
source ~/.venvs/poc2-dashboard/bin/activate
make demo                     # ROS_DOMAIN_ID=42 GZ_PARTITION=poc2-demo by default
```

Pass: the preflight prints nothing, the 5 numbered notes appear (`demo.sh` 138-156), and B8's curl works against it.
Fail: `blocked: ...` lines name what is missing; `another demo is starting or running` = lock held (lab 9.2).
The fixed waits (20 s and 10 s) may be too short on a cold start: lab 9.5 shows the symptom; raise
`SIM_WAIT_S=40 NODE_WAIT_S=20 make demo`.

## What to record when it passes

- In `PROGRESS.md` and the ship plan step 6: date, the order's `orderId`, the final state line, and a screenshot.
- In `learn/PORTFOLIO-draft.md`: bullet 3 changes from "test-only" to "live on the PC (date)".

## Open questions

- Approve A1 (pip `paho-mqtt==2.2.0` in the image, not apt `python3-paho-mqtt`) and the rebuild?
- Approve A2 (a venv at `~/.venvs/poc2-dashboard` with the four pinned packages)?
- Apply A3 (preflight checks `CallbackAPIVersion`, plus a test)?
