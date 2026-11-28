# Algorithm card: ros2_ws/src/amr_vda5050/amr_vda5050/messages.py

## 1. Purpose

Builds the VDA 5050 3.0.0 messages the bridge sends (connection, order for the dashboard, state) and checks the orders and instant actions it receives, using the official field names.

## 2. Inputs and outputs

- Input to builders: a `HeaderCounter`, the `BridgeConfig`, and for orders a list of `Pose` (x and y in metres on the map, theta in radians).
- Output of builders: a Python dictionary that `json.dumps` turns into the MQTT payload. Every message starts with headerId (integer, counts up from 1), timestamp (UTC text like `2026-11-05T06:00:00.000Z`), version `"3.0.0"`, manufacturer, serialNumber.
- Input to parsers: a dictionary from `json.loads` of an incoming order or instantActions message.
- Output of parsers: `ParsedOrder` (order id, orderUpdateId, nodes and edges) or a list of `InstantAction`, or a `ValueError` whose text names the missing field.
- Input and output of `build_state`: a `RobotStatus` (position in metres and radians, state of charge in percent 0 to 100, driving flag, errors) to a state dictionary with the 18 mandatory fields.

## 3. Algorithm

1. Count headers. Each publisher has its own `HeaderCounter`. The counter starts at 1 and goes up by one for each message, under a lock because the MQTT thread and the ROS thread both send. A fleet uses headerId to spot lost or repeated messages. `ros2_ws/src/amr_vda5050/amr_vda5050/messages.py:HeaderCounter.next`
2. Stamp the time in UTC, to the millisecond, ending in "Z", the ISO 8601 form the schema expects. `ros2_ws/src/amr_vda5050/amr_vda5050/messages.py:now_iso`
3. Start every message with the five header fields. `ros2_ws/src/amr_vda5050/amr_vda5050/messages.py:base_header`
4. Build a connection message from one of the four connection states; any other text is refused before it reaches the broker. `ros2_ws/src/amr_vda5050/amr_vda5050/messages.py:build_connection`
5. Build an order for N stations. Station i becomes a node with sequenceId 2i and a nodePosition in metres and radians on map "map". Theta is wrapped to the same heading from -pi to pi (4.0 rad becomes 4.0 - 2 pi), because the official schema allows only that range and the dashboard accepts up to 2 pi; x, y and theta must be finite. Between two stations an edge with sequenceId 2i+1 joins them. The fleet walks the sequence in increasing order, nodes and edges alternating. `ros2_ws/src/amr_vda5050/amr_vda5050/messages.py:build_order`
6. Check an incoming order: all 9 mandatory fields must be present and version must be "3.0.0". The reason for each refusal is written into the error text. `ros2_ws/src/amr_vda5050/amr_vda5050/messages.py:parse_order`
7. Read each node: nodeId, sequenceId, released and actions are required. A node with a nodePosition must also have x, y and mapId; the numbers must be finite, because NaN would pass every later comparison silently, and theta must be from -3.14159265359 to 3.14159265359 (the schema's own limits). An order outside that range is refused, not wrapped: it came from outside and breaks the contract. `ros2_ws/src/amr_vda5050/amr_vda5050/messages.py:_parse_node`
8. Read the action lists as (actionId, actionType) pairs, refusing an entry with a missing blockingType. `ros2_ws/src/amr_vda5050/amr_vda5050/messages.py:_parse_actions`
9. Check an instantActions message the same way: 6 mandatory header and list fields, then each action needs actionId, actionType and blockingType, and blockingType must be NONE (instantActions.schema: "The blocking type of an instant action is always NONE"). `ros2_ws/src/amr_vda5050/amr_vda5050/messages.py:parse_instant_actions`
10. Make an error entry with errorType, errorLevel (WARNING, URGENT, CRITICAL or FATAL) and a description. `ros2_ws/src/amr_vda5050/amr_vda5050/messages.py:make_error`
11. Assemble the state from `RobotStatus`: the order fields, node and edge states still to do, the power block (stateOfCharge and charging), operatingMode "AUTOMATIC", the errors list, and safetyState with no emergency stop. The position is added only when a pose is known. `ros2_ws/src/amr_vda5050/amr_vda5050/messages.py:build_state`

## 4. Parameters and decisions

- VDA_VERSION "3.0.0": the official version, fixed by the spec.
- THETA_LIMIT 3.14159265359 and INSTANT_BLOCKING_TYPE "NONE": copied from order.schema, state.schema and instantActions.schema (found by `tests/test_vda5050_e2e.py`, 2026-11-29).
- MAP_ID "map": one map for the POC warehouse; the official node position and robot position both need a mapId.
- CONNECTION_STATES ONLINE, OFFLINE, HIBERNATING, CONNECTION_BROKEN: the official enum in connection.schema. The plan and `mqtt_topics.json` say CONNECTIONBROKEN; the schema does not.
- The node spacing of the order and the orderUpdateId are set by the caller, the dashboard in this POC.
- No decisions.yaml key is read here; the state interval and identity come from `config.py`.

## 5. What breaks

- headerId reset to 0 after a restart: the fleet may drop messages it thinks are repeats. Restarting the counter is a protocol fault, so the bridge keeps the counter for the whole run.
- Sequence IDs out of order: the robot drives the stations in a different order from the one sent, and the map shows the path crossing the warehouse.
- A timestamp without "Z" or with a local offset: the fleet reads a different time, and order age checks fail.
- A nodePosition with NaN or infinity: the schema rejects it; in the bridge it is refused before it reaches Nav2.
- A heading past pi from the dashboard: before 2026-11-29 it went out unchanged, so the order and the bridge's state broke the schema and a strict fleet manager would refuse them.
- An order without the version field or with "2.0.0": refused with a clear error, so a wrong fleet cannot drive the robot.
- Missing `mobileRobotPosition` when the robot is lost: the state is still valid, but the dashboard shows position as none. That is the correct signal.

## 6. Diagram

```mermaid
flowchart TD
    A[HeaderCounter] --> B[base_header]
    B --> C[build_connection]
    B --> D[build_order]
    B --> E[build_state]
    F[incoming JSON] --> G[parse_order]
    F --> H[parse_instant_actions]
    G --> I[NodeGoal and EdgeGoal]
    E --> J[state to MQTT]
```
