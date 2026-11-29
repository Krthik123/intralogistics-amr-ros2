# Algorithm card: tests/test_vda5050_schema.py

## 1. Purpose

Proves that the bridge's messages are valid VDA 5050 3.0.0 messages: every message it builds is checked against the official JSON schemas, and the bridge's order flow is walked through with a recording publisher and no broker.

## 2. Inputs and outputs

- Input: the four official schema files in `tests/data/vda5050-3.0.0/` (order, instantActions, state, connection), and the real `BridgeConfig` from `contracts/mqtt_topics.json` and `decisions.yaml`.
- Output: pass or fail per test; on failure, every schema error with its field path, for example `connectionState: 'X' is not one of [...]`.

## 3. Algorithm

1. Load a schema file. Try strict JSON first; if the official file is not strict JSON (order.schema has one trailing comma), remove trailing commas before a closing brace or bracket and load again. The file on disk is not changed. `tests/test_vda5050_schema.py:load_official`
2. Build a validator for that schema with the 2020-12 draft named in the file, and check the schema itself first, so a broken schema fails the test rather than passing everything. `tests/test_vda5050_schema.py:validator_for`
3. Validate a message and collect every error with its path; the test fails with all of them, not just the first. `tests/test_vda5050_schema.py:assert_valid`
4. Check that the bridge's required-field lists equal the official required lists, and that there are 9 order fields and 18 state fields. A new official version would break this first. `tests/test_vda5050_schema.py:test_mandatory_fields_match_the_official_schemas`
5. Build a three-station order and a one-station order and validate both; check the node sequence 0, 2, 4 and the edge sequence 1, 3. `tests/test_vda5050_schema.py:test_built_orders_validate`
6. Build every connection state and a state with a pose, a warning, a goal and a battery reading, and validate each. `tests/test_vda5050_schema.py:test_built_connection_messages_validate`, `tests/test_vda5050_schema.py:test_built_state_messages_validate`
7. Walk the order through the bridge: accept it, hand out station 1 once, mark it reached, check the state after each step, then reach station 2 and see driving go false. `tests/test_vda5050_schema.py:test_valid_order_is_accepted_and_visited_in_turn`
8. Check the refusals: a stale update, a second order while one runs, a wrong version, a missing field, node actions, and bad JSON. Each refusal must still produce a valid state. `tests/test_vda5050_schema.py:test_order_update_needs_a_higher_order_update_id`, `tests/test_vda5050_schema.py:test_second_order_is_refused_while_one_is_running`, `tests/test_vda5050_schema.py:test_order_with_wrong_version_or_missing_field_is_refused`, `tests/test_vda5050_schema.py:test_invalid_json_is_reported_and_never_raises`
9. Check the instant actions: cancelOrder and startPause are FINISHED, an unknown action is FAILED, and each flag is read once. `tests/test_vda5050_schema.py:test_cancel_and_stop_instant_actions`
10. Check pausing as VDA 5050 3.0.0 section 6.2.3 defines it: startPause sets `paused` true, stops driving and keeps the order; stopPause clears it and hands the interrupted station out again, once; an order runs to the end after a pause and resume; a stopPause with no pause changes nothing; an order received while paused waits for the resume. `tests/test_vda5050_schema.py:test_start_pause_pauses_and_keeps_the_order`, `test_stop_pause_resumes_the_same_station`, `test_order_finishes_after_pause_and_resume`, `test_stop_pause_without_a_pause_changes_nothing`, `test_order_received_while_paused_waits_for_resume`
11. Check the Q27 conformance fixes, each against the official schemas: 9 wrong-type fields refused (each also refused by the official order.schema, which the test asserts), orders and instant actions for another manufacturer or serial number refused, a node on another mapId refused, rejections naming orderId and orderUpdateId (and nodeId on a failed goal), 50 unsupported actions leaving one warning, clearInstantActions emptying the list without undoing a pause, and a bad-JSON warning cleared by the next accepted order. `tests/test_vda5050_schema.py:test_order_fields_must_have_their_schema_type` and the 8 tests after it

## 4. Parameters and decisions

- Schema version: 3.0.0, the tag of VDA5050/VDA5050 downloaded for this card (the tag exists; the `main` branch was not used).
- No decisions.yaml value is set by these tests; they read the real one.

## 5. What breaks

- A builder that drops a mandatory field: the schema test names the field. This is the test's whole job.
- A schema file replaced by a newer version: the required-field test fails first, before any message test.
- A validator that skips the schema check: an invalid schema would make every message pass; `check_schema` prevents that.
- Only the first error printed: the fix would be slower; the test prints all errors.
- Tests run against the wrong topic names: the bridge tests would pass while the real broker never sees the messages; the end-to-end check on the PC covers that.

## 6. Diagram

```mermaid
flowchart LR
    A[official schema files] --> B[validator_for]
    C[bridge builders] --> D[message dict]
    D --> B
    B -->|errors| E[test fails with paths]
    B -->|none| F[test passes]
    G[recording publisher] --> H[bridge flow tests]
    H --> D
```
