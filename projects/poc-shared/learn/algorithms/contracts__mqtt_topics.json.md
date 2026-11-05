# Algorithm card: contracts/mqtt_topics.json

## 1. Purpose

Name every MQTT topic the two POCs and the dashboard use, with who publishes, who listens, and the fields of each message, so the POCs join through two messages and no guessing.

## 2. Inputs and outputs

- Input: nothing at run time. This is a document that the tests and the coder read.
- Output (used by the tests): a dictionary of topic names, each with publisher, subscriber, quality of service (QoS, the delivery guarantee: 1 means at least once), retain flag (the broker keeps the last message for new listeners), and the payload fields with their types and units.
- Units written in the file: metres, radians, seconds, percent for battery, ISO 8601 UTC time strings.

## 3. Algorithm

1. The test loads the file as JSON and reads the topic dictionary. `tests/test_contracts.py:test_mqtt_topics`
2. The test checks that the POC1 topics omnisort/order, omnisort/state and dashboard/metrics exist. `tests/test_contracts.py:test_mqtt_topics`
3. The test checks that the four VDA 5050 topics exist under uagv/v3/<manufacturer>/<serial>/, namely order, instantActions, state and connection. `tests/test_contracts.py:test_mqtt_topics`
4. The test checks that every topic has publisher, subscriber, qos, retain and payload, and that each VDA 5050 payload names version 3.0.0. `tests/test_contracts.py:test_mqtt_topics`
5. Rule for later cards: the bridge (B6) and the loop (B7) must take their topic names from this file, not retype them. This card's test does not yet check that they do. `tests/test_contracts.py:test_mqtt_topics`

## 4. Parameters and decisions

- Broker: Mosquitto on 127.0.0.1 port 1883. Set by the plan (P2-6 broker row).
- QoS 1 and retain true for state topics: a new dashboard sees the last state at once. Set by the coder; a choice, not a Karthik decision.
- VDA 5050 version 3.0.0 and the topic pattern uagv/v3/<manufacturer>/<serial>/<kind>. Set by the plan (Fleet row) and the official VDA 5050 spec.
- Which robot states the dashboard shows: Karthik's decision p2_6_dashboard_robot_state in contracts/decisions.yaml.

## 5. What breaks

- A topic misspelt in one program (for example omnisort/orders): the message goes to nobody and the dashboard shows nothing, with no error. The test catches a missing name, not a typo in code.
- QoS 0 on an order: a message lost on a reconnect means an order never arrives and the robot sits idle.
- A field missing from a VDA payload: the official schema test fails in block P2-6.
- retain false on the state topic: a dashboard opened late shows no state until the robot's next update.

## 6. Diagram

```mermaid
flowchart LR
    D[dashboard] -->|omnisort/order| L[POC1 loop]
    L -->|omnisort/state| D
    L -->|dashboard/metrics| D
    D -->|uagv/v3 order| B[VDA bridge]
    B -->|uagv/v3 state| D
    B -->|uagv/v3 connection| D
```
