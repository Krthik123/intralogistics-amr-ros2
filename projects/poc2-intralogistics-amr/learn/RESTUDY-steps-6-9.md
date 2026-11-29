# Restudy sheet: POC2 steps 6-9 (fleet order, quote, real lidar log, ship)

One page to reread before an explain-back. Every quote is copied from the file and line named
(ROS paths are under `ros2_ws/src/`, shared paths under `projects/poc-shared/`). Written 2026-11-29.
**None of steps 6-9 has run live.** Step 6 needs the image rebuilt with paho-mqtt 2.x from pip (`pip install paho-mqtt==2.2.0`; the Ubuntu package `python3-paho-mqtt` is 1.6.1 and too old, see `learn/STEP6-LIVE-CHECKLIST.md` 15-24), step 8 needs
`rosbags` and a download: both wait for Karthik's yes. Step 7 is plain Python and runs today (`make quote`).

## Step 6: the dashboard sends a VDA 5050 order and the robot drives it

**MQTT** = a message bus: programs publish to named topics on a **broker** (here Mosquitto), and every subscriber
of that topic gets the message. **VDA 5050** = the German standard for the JSON a fleet manager and a robot
exchange over MQTT: `order` (where to go), `instantActions` (do this now), `state` (where I am), `connection` (am I online).

```
 browser ─POST /api/amr/orders─► dashboard (PC) ─order─► broker ─order─► vda_bridge (container) ─goToPose─► Nav2
                                     ▲                     │                     │
                                     └──── state, connection (retained) ◄────────┘  1 message a second
 topic = uagv/v3/OmniSortLab/amr-01/<kind>
```

- **Topic names are built, not typed**: `amr_vda5050/config.py` 127 `template = f"uagv/v3/<manufacturer>/<serial>/{kind}"`;
  the two words come from `contracts/decisions.yaml` 117 `manufacturer: OmniSortLab` and 118 `serial_number: amr-01`.
  The dashboard and the bridge read the same file, so they cannot disagree unless one is given another copy.
- **Dashboard side**: `dashboard/app.py` 54 `x: float = Field(ge=-500.0, le=500.0, ...)  # metres on the warehouse map`;
  156-158 turns the stations into `Pose` objects and calls `build_order(...)`; 161 publishes it on `settings.topics["order"]`.
- **The order shape**: `amr_vda5050/messages.py` 104 "node, edge, node, edge ... with sequenceId 0, 1, 2 ...";
  116 `"nodeId": f"station-{index + 1}"`; 119 theta goes through `wrap_angle` (84: `math.remainder(theta, math.tau)`,
  so 4.0 rad becomes 4.0 - 2 pi; the official schema allows only -pi..pi).
- **Bridge accepts or rejects** (`amr_vda5050/bridge.py` `handle_order` 95-124): same orderId needs a higher
  orderUpdateId (107-108); a new order while one runs is refused (110-111); no released node, a node with no
  position, or **any node or edge action** is refused (115-123: "node and edge actions are not supported by this bridge yet").
  A refusal is a WARNING in the next `state` message, never a silent drop (329-333 `_reject_locked`), and it names the orderId and orderUpdateId
  (`errorReferences`, Q27). Before any of that, `messages.py` refuses wrong JSON types and messages for another robot
  or another map (`learn/VDA5050-CONFORMANCE.md`).
- **One station at a time**: `bridge.py` 175-181 `take_next_goal` hands out `pending[0]` once (never while paused); `amr_vda5050/ros_node.py`
  98-103 sends it with `self._navigator.goToPose(...)`; 105-111 on finish calls `on_goal_reached` or `on_goal_failed`.
- **No retries here**: `ros_node.py` 4-5 "Retries are not here: the mission node (amr_mission) owns them."
  `bridge.py` 212 "The order stops with a CRITICAL error".
- **Instant actions**: `bridge.py` 33 `SUPPORTED_INSTANT_ACTIONS = ("cancelOrder", "startPause", "stopPause",
  "clearInstantActions")`; anything else is answered FAILED (150-163). Pausing follows VDA 5050 3.0.0 section 6.2.3 (34-37): `startPause` "Activates the
  pause mode" (294-301 `_start_pause_locked`: `paused` true, order kept, station marked unsent); `stopPause`
  "Deactivates the pause mode" (303-308 `_stop_pause_locked`: the same station is handed out again). `ros_node.py`
  93-94: a cancel or a pause calls `self._navigator.cancelTask()`. (Fixed 2026-11-29, Q26; before that the bridge
  had the two meanings backwards.)
- **Online / offline**: `mqtt_link.py` 36 the **last will** (the message the broker sends for a client that vanishes)
  is `CONNECTION_BROKEN`; 44-59 on a clean stop the bridge publishes `OFFLINE` itself and waits up to 2 s for it.
- **Where the broker is**: `config.py` 91 `host = environ.get(ENV_BROKER_HOST, "").strip() or str(broker["host"]).strip()`;
  `docker-compose.yml` 24 `- MQTT_HOST=broker` (inside the container `127.0.0.1` would be the container itself).
- **What blocks the live run**: `amr_vda5050/package.xml` 15 `<exec_depend>python3-paho-mqtt</exec_depend>`, but
  `docker/Dockerfile` 25-34 does not install it; `tools/demo.sh` 99-100 refuses to start for exactly this reason.
- **Tested without a broker**: `tests/test_vda5050_e2e.py` runs the real dashboard endpoint, bridge and node loop on a
  fake in-memory broker and checks every message against the official 3.0.0 schemas (`poc-shared/tests/data/vda5050-3.0.0/`).

## Step 7: the quote (how many robots and chargers, and the price in rupees)

```
 factory_inputs.yaml ─► check every source ─► p10 fleet sim: fewest robots that meet the target
   (value, unit,          (file:line holds        │
    source)                the number)            ▼
                                            busy s per move ─► p06x charger planner ─► chargers ─► capex, payback
```

- **Every input carries its source**: `quote/factory_inputs.yaml` 3-6: a source is either `<file>:<line>` (the tool
  checks the line holds the number) or `assumed: ...` (listed on the page as not real).
- **The check**: `tools/factory_quote.py` 117-124: "a single number: its first cited line must show it", whole tokens
  only (121-122). So changing `speed_m_per_s` to 0.25 without changing its source fails with
  `nav2_params.yaml:170 does not contain the value 0.25` (checked on a scratch copy, 2026-11-29).
- **Robots**: `factory_quote.py` 242-246: run p10's search, keep the fleets that meet the target, take the smallest
  (`chosen = min(meeting, key=lambda row: row.robots)`); 245 none meets it -> "raise fleet_search.max_robots".
- **Chargers**: 250 `busy_s_per_task = chosen.utilisation_mean * chosen.robots * 3600.0 / chosen.throughput_per_hour`,
  then 252 `plan_chargers(...)` (p06x).
- **Payback**: 257-259 `capex_total = cost.capex_total_inr + charger_capex` and
  `payback = capex_total / (net / 12.0) if net > 0 else None` (None = never pays back).
- **Today's answer** (`quote/factory-quote.md`): 2 robots, 1 charger, ₹51,50,000 capex, payback 247 months at
  2 shifts and the legal minimum wage. Only 3 shifts, the higher ASI wage and a robot 40 % cheaper get under 36 months (35 months at 6 days, 29 at 7).
- **The business-case guard**: `tools/business_case.py` 378-382: every scenario row is "the base quote with one
  change", so if the inputs file drifts from the base (2 shifts, 6 days, legal minimum, list price) the page refuses to build.
- **Honest limit**: the quote's floor still uses the warehouse stations (`factory_inputs.yaml` 43
  `machine_A, at: [10, 1]} # mission.yaml pick_up, map (2, 0)`), not the step 4 factory stations.

## Step 8: a real lidar recording through the same SLAM

A **bag** = a ROS recording of topics with their timestamps, replayed with `ros2 bag play`. The Intel Research Lab
log (2003, public, CARMEN text format) is converted to a bag with `/scan` and `/odom`.

```
 intel.clf (text) ─parse FLASER, ODOM─► sort by time ─► rosbags Writer ─► bag ─ros2 bag play --clock─► EKF + slam_toolbox ─► map
                                                                         + static base_link -> laser by hand
```

- **Parse**: `tools/radish_to_bag.py` 102-104 the line layouts ("FLASER: n, n range values, x y theta ..., then
  ipc_timestamp ipc_hostname logger_timestamp"); 116 `timestamp = float(tokens[-3])`; a bad line raises with its
  line number (125), it is never skipped quietly.
- **Scan**: 151 readings at or above 81.91 m become `inf` ("no return"); 158-160 beams spread evenly over 180 degrees.
- **Time order**: 198 "Records are sorted by time first, because a bag must be in time order"; 204-205 an existing
  output folder stops the run (no overwrite).
- **No ROS needed to write it**: 6 "pure-Python rosbags writer"; replay needs the Jazzy image.
- **The missing link**: 7-8 "The bag holds no /tf ... a static base_link -> laser transform must be published by hand"
  (without it slam_toolbox drops every scan). The EKF (`launch/slam.launch.py` 35-43) makes odom -> base_link from `/odom`.
- **Clock**: `slam.launch.py` 57 `use_sim_time` default `true`, so the bag must be played with `--clock`
  (the bag's own 2003 timestamps become ROS time).
- **IMU**: `config/ekf.yaml` 27 `imu0: /imu`. The log has no IMU, so the EKF runs on `/odom` alone.
- **Which log**: `contracts/decisions.yaml` 107 `p2_5_real_log: intel_lab`; 134 the URL, "unverified on the PC".

## Step 9: ship (one command, honest README, video, teach-back)

```
 make demo ─► tools/demo.sh: lock ─► preflight ─► build ─► broker ─► ONE container: sim ─► localize ─► Nav2 ─► bridge
                                                                             └─► dashboard on the PC (foreground)
 tools/record_demo_video.sh: demo in background ─► wait for ONLINE ─► ffmpeg 210 s ─► send one order
```

- **One demo at a time**: `tools/demo.sh` 133-134 `flock -n 9` on one lock for the whole PC; 84-88 refuses while any
  `poc2-stack-*` runs; 90-93 refuses while another amr container (e.g. `make sim`) runs.
- **Isolation in every command**: 61 `ISOLATE=(-e "ROS_DOMAIN_ID=$ROS_DOMAIN_ID" -e "GZ_PARTITION=$GZ_PARTITION")`;
  51-58 refuse a domain above 101 or a partition with other characters (checked by dry run: `ROS_DOMAIN_ID=150` and
  `GZ_PARTITION=bad/name` both exit 2).
- **The stack, in order**: 73-77 sim, wait `SIM_WAIT_S` (20 s), localize, wait 10 s, Nav2, wait 10 s, then
  `exec ros2 run amr_vda5050 vda_bridge`. Fixed waits, not readiness checks: a slow PC can start Nav2 too early.
- **Video**: `tools/record_demo_video.sh` 30 `VIDEO_S="${VIDEO_S:-210}"  # 3.5 minutes`; 114 waits for
  `"robot_connection": "ONLINE"`; 44 `--factory` sends the step 4 stations (cnc_1_out -> line_in_mid) instead of the
  warehouse ones. 11-13: the sim still loads the warehouse world (`launch/sim.launch.py` 16 `warehouse.sdf`), so the
  factory order drives in a hall that still looks like a warehouse.
- **Wayland caution**: `record_demo_video.sh` 18-20: x11grab sees only X11 windows; the browser may record black.
- **README draft**: `README-ship-draft.md` is a proposal, not applied; its "What is not real yet" list is the honest part.
  Two of its lines are now out of date: the factory world exists as a draft (step 4) and the quote is joined (step 7).

## Say it in one breath

The dashboard turns stations into a VDA 5050 order on an MQTT topic built from decisions.yaml; the bridge checks it,
hands Nav2 one station at a time, and reports state every second, with CONNECTION_BROKEN as its last will; the quote
runs p10 for the fewest robots and p06x for chargers, refusing any number whose cited line does not hold it; the
Intel log becomes a bag with /scan and /odom that SLAM can map once a static base_link -> laser is added and the bag
plays with --clock; and `make demo` starts all of it, one demo at a time, isolated by ROS_DOMAIN_ID and GZ_PARTITION.
