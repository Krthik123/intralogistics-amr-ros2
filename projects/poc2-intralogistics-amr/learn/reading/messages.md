# Reading guide: `messages.py` (VDA 5050, the language between fleet manager and robot)

File: `ros2_ws/src/amr_vda5050/amr_vda5050/messages.py`, 290 lines. Written 2026-11-29 for a reading session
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

## Lines 19-35: the fixed lists
- 19 `VDA_VERSION = "3.0.0"`; 20 one map, `"map"`, because `mapId` is mandatory.
- 21 the four allowed connection states: ONLINE, OFFLINE, HIBERNATING, CONNECTION_BROKEN.
- 22-34 the mandatory fields of an order, of instantActions, and of one action.
- 35 error levels: WARNING, URGENT, CRITICAL, FATAL.

## Lines 38-65: the header, shared by every message
- `HeaderCounter` (38-48): headerId goes 1, 2, 3 ... A **lock** (43, 46) stops two threads (MQTT and API, 39)
  from taking the same number at once.
- `now_iso` (51-54): UTC time with milliseconds, ending in `Z`.
- `base_header` (57-65): the five fields: headerId, timestamp, version, manufacturer, serialNumber.

## Lines 68-76: `build_connection`
ONLINE when connected; CONNECTION_BROKEN is registered with the broker as the robot's **last will**, so the fleet
manager hears "connection lost" even if the robot dies without saying goodbye; OFFLINE is the orderly goodbye the
bridge publishes itself on shutdown (`bridge.py: connection_will`, `connection_goodbye`). VDA 5050 3.0.0's
connection.schema asks for exactly this split.

## Lines 79-117: `build_order` (used to send test orders)
An order is a path: **nodes** (places) joined by **edges** (the drive between them), numbered in one sequence:
node 0, edge 1, node 2, edge 3 ... (96, 107 `2 * index`, 114 `2 * index + 1`). Every node is `released: True`
(108), meaning the robot may go there now.
Ask: why odd and even numbers? (So one counter orders nodes and edges together, as the standard asks.)

## Lines 120-155: plain holders for what comes in
`NodeGoal` (has_position False when the order gave no place, 122), `EdgeGoal`, `ParsedOrder`, `InstantAction`.

## Lines 157-219: checking an incoming order (read slowly)
- `_require_keys` (157-162): names exactly which mandatory field is missing.
- `_check_version` (165-167): refuse anything that is not 3.0.0.
- `_parse_actions` (170-177): every action needs actionId, actionType, blockingType.
- `_parse_node` (180-200): a node with no position is allowed (184-185); a position must have x, y, mapId (186)
  and finite numbers (189-190: no NaN or infinity, which would send Nav2 nowhere).
- `parse_order` (203-219): all of the above, for every node and edge.
The rule: a bad message raises `ValueError` with the field that is wrong (204), before the robot moves.

## Lines 222-237: instant actions and errors
`parse_instant_actions` (222-230): orders like "pause" or "cancel" that act at once, outside the path.
`make_error` (233-237): one entry of the state's error list, level checked.

## Lines 240-290: `RobotStatus` and `build_state`, the robot's report
`RobotStatus` (240-257) holds everything the robot reports, changed under a lock by the bridge (242).
`build_state` (260-290) writes the 18 mandatory fields (261): order progress, driving, action states, battery
(276 `powerSupply`), operating mode, errors, safety state; plus the robot's position only once one is known (282-289).
Honest limits to name: 277 `"operatingMode": "AUTOMATIC"` and 279 `safetyState` are fixed values, not read from
the robot; the sim has no battery, so `state_of_charge` is whatever the bridge sets.

## Explain it back in one breath
Every message gets the same counted, timestamped header; orders coming in are checked field by field against the
3.0.0 rules before the robot uses them, and the state going out reports order progress, battery, errors and
position, with the official schemas as the test.
