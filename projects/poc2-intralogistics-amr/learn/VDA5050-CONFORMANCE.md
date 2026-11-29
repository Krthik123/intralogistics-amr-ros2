# VDA 5050 3.0.0 conformance sweep (Q27, 2026-11-29)

Every message the bridge sends or reads, checked field by field against the official 3.0.0 JSON schemas saved
unchanged in `projects/poc-shared/tests/data/vda5050-3.0.0/` (connection, instantActions, order, state; from
VDA5050/VDA5050 tag 3.0.0). Quotes below are the schemas' own `description` texts. Checked in plain Python only:
nothing here ran on the robot or with a real broker.

**VDA 5050** = the German standard for how a fleet manager gives jobs to robots of any maker (JSON over MQTT).
**Schema** = a machine-readable list of the fields a message must and may have, and their types.

## Result in one table

| Message | Direction | Mandatory fields | Found and fixed tonight | Left on purpose |
| --- | --- | --- | --- | --- |
| `connection` | robot sends | 6 of 6, enum checked | nothing | the last will's headerId is always 1 (G7) |
| `order` | robot reads | 9 of 9 checked present | F1 types, F2 wrong robot, F3 other map, F4 rejection references | edge limits, deviations, trajectories (G1-G3) |
| `instantActions` | robot reads | 6 of 6, blockingType `NONE` | F1 types, F2 wrong robot, F5 clearInstantActions, F6 one warning | actionParameters ignored (G4) |
| `state` | robot sends | 18 of 18, plus `paused` (Q26) | F4 errorReferences, F6 bounded errors, F7 stale bad-JSON warning | operatingMode and safetyState fixed (G5) |
| `factsheet` | robot sends | not built | — | schema not on disk (G6, needs a yes) |
| `visualization` | robot sends | not built | — | schema not on disk (G6, needs a yes) |

Tests: `cd projects/poc-shared && python3 -m pytest tests/test_vda5050_schema.py -q`: **42 passed** (25 before
Q27). The 17 new tests fail on the code before commit `6838cc0` (checked by putting the old two files back:
17 failed, 25 passed) and pass after it.

## What was wrong and what changed

Line numbers are in `ros2_ws/src/amr_vda5050/amr_vda5050/` as of commit `6838cc0`.

- **F1 Types were coerced, not checked.** The parser used Python's `int()`, `float()`, `bool()` and `str()`. So the
  JSON string `"false"` for `released` became `True`: order.schema says `released` "True indicates that the node is
  part of the base. False indicates that the node is part of the horizon", so the robot would have driven a node
  the fleet had only planned. `"0"`, `1.5`, `true` and `-2` were also accepted as `sequenceId` or `orderUpdateId`
  (the schemas say integer, minimum 0). Now `messages.py` 185-222 (`_string`, `_count`, `_flag`, `_number`,
  `_list`) refuse any other JSON type with the field's name. Test: `test_order_fields_must_have_their_schema_type`
  (9 cases; each one is also refused by the official schema, which the test checks).
- **F2 Messages for another robot were accepted.** The topic carries the serial number, but the payload's
  `manufacturer` and `serialNumber` ("Serial number of the mobile robot") were never compared. A mis-routed order
  for `amr-99` would have moved `amr-01`. Now `_check_header` (`messages.py` 225-236) refuses it when the bridge
  passes its own identity (`bridge.py` 98 and 129). Test: `test_messages_for_another_robot_are_refused`.
- **F3 Nodes on another map were accepted.** order.schema: `mapId` is the "Unique identification of the map in
  which the position is referenced". The robot has one map (`MAP_ID = "map"`); x and y on `hall-2` would have been
  driven as if they were on ours. Now refused (`messages.py` 265-269). Test: `test_node_on_another_map_is_refused`.
- **F4 Rejections did not say which order.** order.schema, `orderUpdateId`: "If an order update is rejected, this
  field shall be passed in the rejection message." Every order rejection now carries `errorReferences` with
  `orderId` and `orderUpdateId` (`bridge.py` 102-123, 345-350); a failed goal names its `nodeId` (215); an
  unsupported instant action names its `actionId`. Tests: `test_order_rejections_name_the_order_and_update_id`,
  `test_failed_goal_error_names_the_node`.
- **F5 The instant action list grew for the whole shift.** state.schema: instant action states "are kept in the
  state until restart or action clearInstantActions is executed". The bridge did not know `clearInstantActions`,
  so a 3-shift run kept every entry. Now supported (`bridge.py` 33, 144-149): it empties the list, records itself
  FINISHED, and leaves a pause in place. Test: `test_clear_instant_actions_empties_the_list`.
- **F6 One warning per unsupported action, forever.** Each unsupported instant action appended a new
  `instantActionError`, never removed. state.schema: the errors list holds "All active errors of the mobile
  robot". Now there is one (the newest, with its actionId); every FAILED action is still listed in
  `instantActionStates` (`bridge.py` 150-165). Test: `test_unsupported_instant_actions_keep_one_warning_not_one_per_action`.
- **F7 A bad-JSON warning stayed until restart.** `messageError` is now cleared with the order errors when a new
  order is accepted (`bridge.py` 342). Test: `test_bad_json_warning_is_cleared_by_the_next_accepted_order`.

## Checked and already right

- All 6 connection fields; `connectionState` from the official enum, last will `CONNECTION_BROKEN`, orderly stop
  `OFFLINE` (connection.schema: OFFLINE "has gone offline in a coordinated way").
- All 18 mandatory state fields (`test_mandatory_fields_match_the_official_schemas`), timestamp
  `YYYY-MM-DDTHH:mm:ss.fffZ`, theta inside -pi..pi, `lastNodeId` "" before the first node ("Empty string ("") if no
  lastNodeId is available"), `paused` true or false (Q26).
- headerId counted per topic: order.schema "The headerId is defined per topic and incremented by 1 with each sent
  ... message"; the bridge keeps one counter for state and one for connection.
- Instant action `blockingType` must be `NONE`; order actions must be one of `NONE`, `SOFT`, `SINGLE`, `HARD`.

## Gaps left on purpose (each one is visible, none is silent)

| # | Gap | Why it is left | What would close it |
| --- | --- | --- | --- |
| G1 | Edge `maximumSpeed`, `maxRotationSpeed`, `orientation`, `direction`, `corridor`, `trajectory`, `length` are read past, not obeyed | The POC's speed limits come from the Nav2 speed filter zones; the dashboard never sets these fields | Either refuse an order that sets them (like node actions) or map `maximumSpeed` onto Nav2's speed limit. **Worth a yes: a fleet speed limit is a safety rule, and today it is ignored without a word.** |
| G2 | `allowedDeviationXY`, `allowedDeviationTheta` ignored | Nav2's goal tolerance in `nav2_params.yaml` decides when a station counts as reached | Pass them as the goal checker tolerance per goal |
| G3 | Node and edge actions refused with `orderError` | The bridge runs no pick, drop or charge actions yet | Docking as a node action (step 5 work) |
| G4 | `actionParameters` of instant actions ignored | None of the 4 supported actions needs one | Needed for `initPosition` (set the AMCL pose) |
| G5 | `operatingMode` always `AUTOMATIC`; `safetyState` always no e-stop, no field violation | The simulator has no e-stop button or mode switch | `fieldViolation` could follow the Collision Monitor's stop zone |
| G6 | No `factsheet` and no `visualization` message | Their official schemas are not saved on this PC, and fetching them is a download (not allowed tonight) | Save `factsheet.schema` and `visualization.schema` from tag 3.0.0 next to the other four (2 small text files), then build both with schema tests |
| G7 | The last will is built with a fresh counter, so its headerId is always 1 | The broker sends it, not the bridge, so it cannot be counted at send time | Acceptable; note it if a fleet manager checks headerIds strictly |
| G8 | Order shape rules (nodes even sequenceIds, edges odd, one edge between two nodes) not checked | The schema files do not hold these rules; they are in the standard's text, which is not saved here | Check against VDA 5050 3.0.0 section 6 text when it is read again |
| G9 | `driving` turns true when an order is accepted, about 0.1 s before Nav2 starts moving | state.schema: "True: indicates that the mobile robot is driving and/or rotating"; the ROS side corrects it on its next pass | Set it only from `on_driving` |
| G10 | Every topic is sent at MQTT QoS 1; the standard says QoS 0 for `order`, `instantActions` and `state` | Found during Q29: section 4.1 says "the MQTT QoS level 0 (Best Effort) shall be used for the topics `order`, `instantActions`, `state`, ... QoS level 1 (At Least Once) shall be used for the topic `connection`"; `mqtt_link.py` line 20 sets `QOS = 1` for all, from the shared contract `mqtt_topics.json` | Set QoS 0 on the three topics in `contracts/mqtt_topics.json` and `mqtt_link.py`. Needs a yes, since the contract is shared with the dashboard |

## Open questions for Karthik

- G1: refuse orders that set an edge speed limit, or obey it through Nav2? (My pick: refuse now, obey later.) **Answered by Karthik 2026-11-30 (popup): refuse now, obey later.** Not built yet.
- G6: may the two missing official schema files be saved from GitHub (tag 3.0.0, a few kB, no install)? **Answered by Karthik 2026-11-30 (popup): yes, save them.** Not saved yet.
- G10: move `order`, `instantActions` and `state` to QoS 0 as section 4.1 says (changes the shared contract)? **Answered by Karthik 2026-11-30 (popup): yes, match the standard.** Not changed yet.
