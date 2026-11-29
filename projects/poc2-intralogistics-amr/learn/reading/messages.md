# Reading guide: `messages.py` (VDA 5050, the language between fleet manager and robot)

File: `ros2_ws/src/amr_vda5050/amr_vda5050/messages.py`, 390 lines (303 before the Q26 pause fix and the Q27 conformance checks). Written 2026-11-29 for a reading session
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

## Lines 19-38: the fixed lists
- 19 `VDA_VERSION = "3.0.0"`; 20 one map, `"map"`, because `mapId` is mandatory.
- 21 `THETA_LIMIT`: a heading must be from -3.14159265359 to 3.14159265359 radians, copied from the official schemas;
  22 `INSTANT_BLOCKING_TYPE`: an instant action is always `"NONE"`. Both added 2026-11-29 after the end-to-end test.
- 23 the four allowed connection states: ONLINE, OFFLINE, HIBERNATING, CONNECTION_BROKEN.
- 24-36 the mandatory fields of an order, of instantActions, and of one action.
- 37 error levels: WARNING, URGENT, CRITICAL, FATAL; 38 the four blocking types an order action may have (Q27).

## Lines 41-68: the header, shared by every message
- `HeaderCounter` (41-51): headerId goes 1, 2, 3 ... A **lock** (46, 49) stops two threads (MQTT and API, 42)
  from taking the same number at once.
- `now_iso` (54-57): UTC time with milliseconds, ending in `Z`.
- `base_header` (60-68): the five fields: headerId, timestamp, version, manufacturer, serialNumber.

## Lines 71-79: `build_connection`
ONLINE when connected; CONNECTION_BROKEN is registered with the broker as the robot's **last will**, so the fleet
manager hears "connection lost" even if the robot dies without saying goodbye; OFFLINE is the orderly goodbye the
bridge publishes itself on shutdown (`bridge.py: connection_will`, `connection_goodbye`). VDA 5050 3.0.0's
connection.schema asks for exactly this split.

## Lines 82-127: `wrap_angle`, `Pose` and `build_order` (used to send test orders)
An order is a path: **nodes** (places) joined by **edges** (the drive between them), numbered in one sequence:
node 0, edge 1, node 2, edge 3 ... (111, 117 `2 * index`, 124 `2 * index + 1`). Every node is `released: True`
(118), meaning the robot may go there now. x, y and heading must be finite (112-113), and the heading is wrapped
to the same direction inside -pi..pi (119, `wrap_angle` at 82-84), because the dashboard accepts up to 2 pi and the
schema does not.
Ask: why odd and even numbers? (So one counter orders nodes and edges together, as the standard asks.)

## Lines 130-164: plain holders for what comes in
`NodeGoal` (has_position False when the order gave no place, 140), `EdgeGoal`, `ParsedOrder`, `InstantAction`.

## Lines 167-308: checking an incoming order (read slowly)
- `_require_keys` (167-172): names exactly which mandatory field is missing.
- `_check_version` (175-177): refuse anything that is not 3.0.0.
- The type checks (180-222, added 2026-11-29 in Q27): `_string`, `_count` (an integer of 0 or more), `_flag`
  (true or false), `_number` (finite, 213), `_list`. Why: Python's `bool("false")` is `True`, so before Q27 a node
  the fleet sent as `"released": "false"` (horizon, not yet allowed) would have been driven.
- `_check_header` (225-236): the five header fields have the right types, the version is 3.0.0, and the message is
  for this robot's manufacturer and serial number (refused otherwise, Q27).
- `_parse_actions` (239-248): every action needs actionId, actionType and a blockingType from line 38.
- `_parse_node` (251-279): a node with no position is allowed (258-259); a position must have x, y, mapId (260),
  finite numbers (no NaN or infinity, which would send Nav2 nowhere), a heading inside -pi..pi (263-264: refused,
  not wrapped, because it came from outside and breaks the contract), and this robot's map (265-269, Q27).
- `parse_order` (282-308): all of the above, for every node and edge.
The rule: a bad message raises `ValueError` with the field that is wrong, before the robot moves.

## Lines 311-335: instant actions and errors
`parse_instant_actions` (311-323): orders like "pause" or "cancel" that act at once, outside the path; a
blockingType other than NONE is refused (318-319).
`make_error` (326-335): one entry of the state's error list, level checked (330), with `errorReferences` (for
example the orderId of a refused order) when the bridge gives them (333-334, Q27).

## Lines 338-390: `RobotStatus` and `build_state`, the robot's report
`RobotStatus` (338-356) holds everything the robot reports, changed under a lock by the bridge (340); 356 `paused`
is True between a `startPause` and the next `stopPause` (VDA 5050 3.0.0 section 6.2.3; added 2026-11-29, Q26).
`build_state` (359-390) writes the 18 mandatory fields (360): order progress, driving, action states, battery
(375 `powerSupply`), operating mode, errors, safety state; the optional `paused` flag (377); plus the robot's
position only once one is known (382-389).
Honest limits to name: 376 `"operatingMode": "AUTOMATIC"` and 379 `safetyState` are fixed values, not read from
the robot; the sim has no battery, so `state_of_charge` is whatever the bridge sets. The full list of what is and
is not covered: `learn/VDA5050-CONFORMANCE.md`.

## Explain it back in one breath
Every message gets the same counted, timestamped header; orders coming in are checked field by field against the
3.0.0 rules before the robot uses them, and the state going out reports order progress, battery, errors and
position, with the official schemas as the test.
