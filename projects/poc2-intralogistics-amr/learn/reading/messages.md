# Reading guide: `messages.py` (VDA 5050, the language between fleet manager and robot)

File: `ros2_ws/src/amr_vda5050/amr_vda5050/messages.py`, 305 lines (was 303 until the Q26 pause fix). Written 2026-11-29 for a reading session
with Claude. Card: `learn/algorithms/ros2_ws__src__amr_vda5050__amr_vda5050__messages.py.md`.

**Big picture first**: **VDA 5050** is the German standard (VDA = the German car-industry association) for how a
**fleet manager** (master control) gives jobs to robots from any maker, as JSON messages over MQTT (a
publish/subscribe message system). This file only *builds* and *checks* those messages; `bridge.py` and
`mqtt_link.py` send them.

```
 fleet manager ── order / instantActions ──► robot   (parse_order, parse_instant_actions: check, then use)
 fleet manager ◄── connection / state ─────── robot   (build_connection, build_state)
```

## Lines 1-7: the promise
Every outgoing message starts with the same five header fields (3-4). Field names are the official ones from the
VDA5050 repository, tag 3.0.0 (4-5), and `projects/poc-shared/tests/test_vda5050_schema.py` checks every built
message against the official JSON schemas (5-6). So "is it really VDA 5050?" has a test, not just a claim.

## Lines 19-37: the fixed lists
- 19 `VDA_VERSION = "3.0.0"`; 20 one map, `"map"`, because `mapId` is mandatory.
- 21 `THETA_LIMIT`: a heading must be from -3.14159265359 to 3.14159265359 radians, copied from the official schemas;
  22 `INSTANT_BLOCKING_TYPE`: an instant action is always `"NONE"`. Both added 2026-11-29 after the end-to-end test.
- 23 the four allowed connection states: ONLINE, OFFLINE, HIBERNATING, CONNECTION_BROKEN.
- 24-36 the mandatory fields of an order, of instantActions, and of one action.
- 37 error levels: WARNING, URGENT, CRITICAL, FATAL.

## Lines 40-67: the header, shared by every message
- `HeaderCounter` (40-50): headerId goes 1, 2, 3 ... A **lock** (45, 48) stops two threads (MQTT and API, 41)
  from taking the same number at once.
- `now_iso` (53-56): UTC time with milliseconds, ending in `Z`.
- `base_header` (59-67): the five fields: headerId, timestamp, version, manufacturer, serialNumber.

## Lines 70-78: `build_connection`
ONLINE when connected; CONNECTION_BROKEN is registered with the broker as the robot's **last will**, so the fleet
manager hears "connection lost" even if the robot dies without saying goodbye; OFFLINE is the orderly goodbye the
bridge publishes itself on shutdown (`bridge.py: connection_will`, `connection_goodbye`). VDA 5050 3.0.0's
connection.schema asks for exactly this split.

## Lines 81-126: `wrap_angle`, `Pose` and `build_order` (used to send test orders)
An order is a path: **nodes** (places) joined by **edges** (the drive between them), numbered in one sequence:
node 0, edge 1, node 2, edge 3 ... (110, 116 `2 * index`, 123 `2 * index + 1`). Every node is `released: True`
(117), meaning the robot may go there now. x, y and heading must be finite (111-112), and the heading is wrapped
to the same direction inside -pi..pi (118, `wrap_angle` at 81-83), because the dashboard accepts up to 2 pi and the
schema does not.
Ask: why odd and even numbers? (So one counter orders nodes and edges together, as the standard asks.)

## Lines 129-163: plain holders for what comes in
`NodeGoal` (has_position False when the order gave no place, 139), `EdgeGoal`, `ParsedOrder`, `InstantAction`.

## Lines 166-230: checking an incoming order (read slowly)
- `_require_keys` (166-171): names exactly which mandatory field is missing.
- `_check_version` (174-176): refuse anything that is not 3.0.0.
- `_parse_actions` (179-186): every action needs actionId, actionType, blockingType.
- `_parse_node` (189-211): a node with no position is allowed (193-194); a position must have x, y, mapId (195),
  finite numbers (198-199: no NaN or infinity, which would send Nav2 nowhere) and a heading inside -pi..pi
  (200-201: refused, not wrapped, because it came from outside and breaks the contract).
- `parse_order` (214-230): all of the above, for every node and edge.
The rule: a bad message raises `ValueError` with the field that is wrong (215), before the robot moves.

## Lines 233-250: instant actions and errors
`parse_instant_actions` (233-243): orders like "pause" or "cancel" that act at once, outside the path; a
blockingType other than NONE is refused (240-241).
`make_error` (246-250): one entry of the state's error list, level checked.

## Lines 253-305: `RobotStatus` and `build_state`, the robot's report
`RobotStatus` (253-271) holds everything the robot reports, changed under a lock by the bridge (255); 271 `paused`
is True between a `startPause` and the next `stopPause` (VDA 5050 3.0.0 section 6.2.3; added 2026-11-29, Q26).
`build_state` (274-305) writes the 18 mandatory fields (275): order progress, driving, action states, battery
(290 `powerSupply`), operating mode, errors, safety state; the optional `paused` flag (292); plus the robot's
position only once one is known (297-304).
Honest limits to name: 291 `"operatingMode": "AUTOMATIC"` and 294 `safetyState` are fixed values, not read from
the robot; the sim has no battery, so `state_of_charge` is whatever the bridge sets.

## Explain it back in one breath
Every message gets the same counted, timestamped header; orders coming in are checked field by field against the
3.0.0 rules before the robot uses them, and the state going out reports order progress, battery, errors and
position, with the official schemas as the test.
