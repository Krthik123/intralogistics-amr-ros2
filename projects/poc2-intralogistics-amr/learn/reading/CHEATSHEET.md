# Cheat sheet: the 10 lines per core file an interviewer will point at

One page per file, for the 5 files in this folder's reading guides. Each row: the line, what it does in plain words,
one question an interviewer is likely to ask, and a short answer. Line numbers were checked against the files on
2026-11-29 (branch `build/poc2-flow2`, after commit 4bfffc9). Read the guide first, then use this to rehearse.

## 1. `mission_logic.py` (the mission's brain): `ros2_ws/src/amr_mission/amr_mission/mission_logic.py`

| Line | What it does | Likely question | Short answer |
|---|---|---|---|
| 20 `GOAL_SEQUENCE = ("pick_up", "drop_off", "dock")` | the fixed order of one cycle | Why a fixed tuple, not a planner? | One job type in the POC; a fixed order is easy to test. A real fleet manager sends orders (step 6). |
| 27-33 `class Outcome` | the four results Nav2 can give, copied from `TaskResult` | Why mirror Nav2's enum, not import it? | So this file never imports ROS and the tests run in plain Python. |
| 36-42 `class Action` | the four things the mission can decide: next, retry, skip, abort | What is the difference between SKIP and ABORT? | SKIP gives up on one station and continues. ABORT stops the whole mission. |
| 52-58 `__post_init__` | refuses a negative retry count or an unknown rule when the rules are created | Why check here and not when it is used? | It fails at start-up, not halfway through a shift. |
| 89-100 `class Mission` | the state machine's memory: index, retries used, state, history | What are the states? | `running`, `done`, `failed`; only `running` accepts results. |
| 120-121 `if self.state != "running": raise` | a result after the end is a bug, so it raises | Why raise and not ignore? | A late Nav2 result must never quietly change a finished mission. |
| 123 `self.events.append(...)` | every attempt is recorded before deciding | What is this used for? | The report (`report()`, 145-167): proof of what happened, retry by retry. |
| 128-130 `CANCELED -> _fail()` | an operator's cancel is never retried | Why not retry a cancel? | A person or the fleet manager chose to stop; retrying would fight them. |
| 132-134 retry branch | retries the same goal while retries remain | Where does `max_retries` come from? | Your decision P2-4 in `decisions.yaml` (line 21 `RETRY_KEY`). |
| 140-145 `_move_on` | next goal, retry counter back to 0, `done` after the last | Why reset `retries_used`? | Each goal gets its own retry budget. |

## 2. `zone_geometry.py` (safety zones as shapes): `ros2_ws/src/amr_bringup/launch/zone_geometry.py`

| Line | What it does | Likely question | Short answer |
|---|---|---|---|
| 19 `MODEL_SDF = ...` | the robot model file is the one source of the robot's size | Why read the model file? | The zones and the dock disagreed (0.20 vs 0.25 m); one source fixed it (night review Q7). |
| 37 `front = pose_x + length / 2` | front edge = collision box centre + half its length | What is `base_link`? | The robot's own frame, at the middle of the body; distances are measured from it. |
| 45 `ROBOT_HALF_WIDTH_M = 0.20` | half the zone width, 2 cm wider than the 0.18 m body | Why wider than the robot? | A margin each side, equal to Nav2's `robot_radius` 0.2 m. |
| 48 `WEDGE_HALF_ANGLE_DEG = 30.0` | how fast a wedge zone widens | Why a wedge? | It sees obstacles stepping in from the side earlier, at the cost of more false slow-downs. |
| 90 `decisions["p2_3_slow_and_stop_zones"]` | reads your P2-3 safety decision | Who chose these numbers? | Me, as a written decision; the code only turns them into shapes. |
| 98-99 `if not 0.0 < stop < slow: raise` | the stop zone must be inside the slow zone | What happens with a bad value? | Nav2 never starts: a wrong safety value stops the launch, not the robot. |
| 110-111 docstring: zone starts at x = 0 | the zone covers the robot's own body | Why include the body? | Scan points off the robot's own parts are then inside the zone from the start and do not trigger a false stop. |
| 114 `reach = front + distance_m` | distance is measured from the front edge, not the centre | Common mistake? | Measuring from `base_link` would make every zone 0.25 m too short. |
| 123-124 `widen = tan(30°)`, `far = ...` | the wedge's far half width | Draw it. | Rectangle to the front edge, then widening by tan 30° per metre. |
| 141-147 `collision_zone_parameters` | the only function `nav.launch.py` calls | How do the shapes reach Nav2? | As the `points` strings of `PolygonSlow` and `PolygonStop`, merged over `collision_monitor.yaml`. |

## 3. `nav.launch.py` (starting Nav2): `ros2_ws/src/amr_bringup/launch/nav.launch.py` + `nav_layout.py`

| Line | What it does | Likely question | Short answer |
|---|---|---|---|
| 8-11 docstring | why the nodes are started here, not by Nav2's stock launch | Why not use `navigation_launch.py`? | The Collision Monitor zones must come from `decisions.yaml`, computed at launch. |
| 28 `from zone_geometry import ...` | brings in the safety shapes | Why a separate file? | Plain Python, tested without ROS. |
| 40-57 `merged_parameter_file` | writes one YAML: Nav2 params + collision monitor + zones + docking | Why one merged file? | Every node reads the same file; no node can get stale zones. |
| 54 `tempfile.mkstemp(...)` | the merged file goes to a temporary file | Where can I see the final values? | That temp file (`/tmp/amr_nav_*.yaml`), or `ros2 param get` on a node. |
| 65 `launch_setup` (with `OpaqueFunction`, 107) | runs once the launch arguments are known | Why an OpaqueFunction? | The file paths are only known when the launch runs, not when it is described. |
| 77-87 one `Node` per spec | starts each Nav2 node with the merged file and sim time | What is `use_sim_time`? | Nodes use the simulator's `/clock`, so time matches Gazebo. |
| 101 `use_docking` default true | starts the docking server for the mission's dock step | What breaks if docking is off but listed? | The lifecycle manager waits forever for it (`nav_layout.py` 8-9). |
| `nav_layout.py` 33 and 39 `("cmd_vel", "cmd_vel_nav")` | controller and recoveries publish to `cmd_vel_nav` | Why remap? | So every motion command passes the velocity smoother and the Collision Monitor before the wheels. |
| `nav_layout.py` 41 collision_monitor | Nav2's last safety check | What does it do? | Slows or stops the robot when scan points enter `PolygonSlow` or `PolygonStop`. |
| `nav_layout.py` 56-57 lifecycle managers | move node groups from unconfigured to active, last | What is a lifecycle node? | A node with states (configure, activate) so the stack starts in a known order. |

## 4. `messages.py` (VDA 5050 messages): `ros2_ws/src/amr_vda5050/amr_vda5050/messages.py`

| Line | What it does | Likely question | Short answer |
|---|---|---|---|
| 19 `VDA_VERSION = "3.0.0"` | the standard version every message carries | What is VDA 5050? | The German standard for fleet manager to robot messages, JSON over MQTT, any robot maker. |
| 24-34 `ORDER_REQUIRED` | the fields an order must have | What is in an order? | Header, `orderId`, `orderUpdateId`, `nodes` (stations) and `edges` (paths between them). |
| 41-51 `HeaderCounter` | headerId 1, 2, 3 ... with a lock | Why a lock? | The MQTT thread and the API thread both send. |
| 60-68 `base_header` | the 5 fields every message starts with | Which five? | headerId, timestamp, version, manufacturer, serialNumber. |
| 175-177 `_check_version` | refuses another version | Why refuse instead of try? | A different version can mean different fields; a clear refusal beats a wrong move. |
| 185-222 type checks, 263-269 theta and map checks | refuses wrong JSON types (the string `"false"` is not false), NaN, infinity, angles outside -pi..pi and another map's nodes | What happens with a bad node? | `ValueError`, and the bridge reports an `orderError` in state; the robot does not move. |
| 282-308 `parse_order` | checks the whole order, then returns plain data | Check then use: why? | Nothing half-checked ever reaches Nav2. |
| 318-319 instant blockingType must be `NONE` | rule from the 3.0.0 schema | What are instant actions? | Commands done at once, outside an order, e.g. `cancelOrder`. |
| 326-335 `make_error` | one error with a level from the official list, plus `errorReferences` | What levels exist? | WARNING, URGENT, CRITICAL, FATAL (line 37). A refused order names its orderId and orderUpdateId, as order.schema asks. |
| 359-390 `build_state` | the robot's report: order progress, driving, battery, errors, `paused` (377), pose | What is missing today? | No battery is simulated (warning `batteryUnknown`); `operatingMode` and `safetyState` are fixed values. `paused` follows VDA 5050: true after `startPause`, false after `stopPause` (fixed 2026-11-29, Q26). |

## 5. `factory_quote.py` (robots, chargers, rupees): `tools/factory_quote.py`

| Line | What it does | Likely question | Short answer |
|---|---|---|---|
| 51 `ASSUMED = "assumed"` | a value may be marked assumed instead of sourced | How do you tell guesses from facts? | Every input is either `assumed` or cites a file and line; the page shows which. |
| 61-72 `Entry` | value + unit + source, never a bare number | Why force a unit? | A number with no unit and no source cannot be defended to a buyer. |
| 103-106 `check_source` start | assumed values pass, everything else is checked | What is checked? | The cited file exists, the line exists, and the line shows the value. |
| 122-125 whole-token match | the value must appear as a whole number on the line | Why so strict? | So `2` is not "found" inside `P2-3` or `1` inside `1,290`. |
| 138-140 empty field check | value, unit and source may not be empty | What fails first on a bad file? | `load_inputs`, before any simulation runs. |
| 311-315 `search` then fewest robots | run p10's fleet search, pick the smallest fleet that meets the target | Why the fewest? | Cheapest fleet that still meets the orders per hour. |
| 314 raise when no fleet meets it | refuses to quote instead of quoting the biggest fleet | Why raise? | A quote that misses the target is worse than no quote. |
| 319 `busy_s_per_task = ...` | busy seconds per move, from p10's own result | Where does the charger sim get its load? | From this line: utilisation x robots x 3600 / moves per hour. |
| 321-323 `plan_chargers(...)` | the p06x battery sim picks the fewest chargers | Why simulate chargers? | 3 shifts back to back leave no idle time to charge; the sim shows the throughput lost. |
| 325-328 capex and payback | robots + chargers capex, payback = capex / monthly net saving | When is payback None? | When the net saving is 0 or less: the robots never pay back. |

## How to use it

1. Cover the last two columns, point at a line, say what it does and answer the question out loud.
2. Any line you cannot explain: open the reading guide's block for it, then the file.
3. Done when all 50 rows can be answered without looking (about 25 minutes, estimate).
