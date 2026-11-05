# Algorithm card: tests/test_broker_roundtrip.py

## 1. Purpose

Proves the parts work together over a real MQTT broker: the robot side (bridge plus MQTT link), the dashboard side (app plus MQTT feed) and a fleet-style client that sends an instant action. It is the only test that touches the network.

## 2. Inputs and outputs

- Input: a broker on 127.0.0.1:1883 (on the PC: Mosquitto 2 from `mosquitto/mosquitto.conf`). Without one, every test is skipped with the reason.
- Input: the real `BridgeConfig` from the contracts.
- Output: pass or fail per scenario; a timeout message when a value does not arrive in 10 seconds.

## 3. Algorithm

1. Check the broker with a plain TCP connect to the host and port from the contracts. If nothing answers, mark the whole file as skipped, so a machine without Docker still passes. `tests/test_broker_roundtrip.py:broker_is_up`
2. Poll a condition every 0.1 seconds until it is true or 10 seconds have passed, so the tests wait for real messages without a fixed sleep. `tests/test_broker_roundtrip.py:wait_for`
3. Start the robot side: the bridge's publish function sends through the real MQTT link, and the link's will and online callbacks are the bridge's own. `tests/test_broker_roundtrip.py:robot_side`
4. Start the dashboard side inside the TestClient lifespan with the real feed, and wait for the feed to connect. `tests/test_broker_roundtrip.py:dashboard_side`
5. Check that the retained ONLINE connection message reaches the dashboard status. `tests/test_broker_roundtrip.py:test_robot_comes_online_and_dashboard_sees_it`
6. Post an AMR order to the dashboard and check that the bridge receives that orderId and hands out station 1. `tests/test_broker_roundtrip.py:test_amr_order_from_dashboard_reaches_the_bridge`
7. Publish a pose and a battery level from the robot side and check the dashboard shows the same values. `tests/test_broker_roundtrip.py:test_robot_state_reaches_the_dashboard`
8. Send a cancelOrder from a separate client, as a fleet would, and check the bridge raises the cancel flag. `tests/test_broker_roundtrip.py:test_cancel_instant_action_from_the_fleet_side_is_obeyed`

## 4. Parameters and decisions

- Wait limit 10 seconds and poll 0.1 seconds: test choices. The broker address comes from the contracts.
- The test uses the same topics the bridge and dashboard use, so a wrong topic name fails here.

## 5. What breaks

- Broker not running: the four tests skip. This is by design, and the reason is printed; it is not a pass.
- Retained message missing: the dashboard test waits 10 seconds and fails with a timeout, which points at the connection message's retain flag.
- Feed subscriptions missing: the state test fails on the battery check.
- Two runs at the same time on one broker: client ids are random, so they do not kick each other out, but the state messages of the two runs mix.

## 6. Diagram

```mermaid
sequenceDiagram
    participant T as Test
    participant B as Bridge with MQTT link
    participant M as Broker
    participant D as Dashboard feed and app
    T->>D: POST AMR order
    D->>M: uagv order
    M->>B: order
    B->>M: state
    M->>D: state
    T->>D: GET status shows robot values
```
