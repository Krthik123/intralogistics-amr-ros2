# Algorithm card: tests/test_mqtt_goodbye.py

## 1. Purpose

Prove the bridge says goodbye properly on the MQTT broker (the message post office). The last will (the message the broker sends for a robot that vanishes) must be CONNECTION_BROKEN, and a clean stop must leave a retained OFFLINE. Before 2026-11-29 the will was OFFLINE and a clean stop sent nothing, so the next demo's dashboard read the old retained ONLINE as a live robot (CodeRabbit, Q10).

## 2. Inputs and outputs

- Input: `amr_vda5050/mqtt_link.py` (`MqttLink`), `bridge.py` (`connection_will`, `connection_goodbye`) and the real contracts in `poc-shared/contracts/`.
- A fake `paho.mqtt.client` records every call (`will_set`, `publish`, `disconnect`, `loop_stop`); paho is not installed on the PC.
- Output: 5 pytest results in under 1 s. No broker, no ROS.
- Run: `python3 -m pytest projects/poc2-intralogistics-amr/tests/test_mqtt_goodbye.py -q` from the repo root.

## 3. Algorithm

1. Put the fake paho in `sys.modules`, reload `mqtt_link`, and build one bridge and one link from the real config. `tests/test_mqtt_goodbye.py:link`
2. The first call the link makes is `will_set` on the connection topic, retained, with CONNECTION_BROKEN (VDA 5050 3.0.0 connection.schema). `tests/test_mqtt_goodbye.py:test_the_registered_last_will_is_connection_broken`
3. `stop` with a goodbye publishes a retained OFFLINE on the connection topic, waits for it with the bounded timeout, then disconnects, then stops the network thread, in that order. `tests/test_mqtt_goodbye.py:test_stop_publishes_a_retained_offline_then_disconnects_then_stops_the_loop`
4. When the broker does not confirm the goodbye, or paho raises because it is not connected, a warning naming the goodbye is logged and the link still disconnects and stops. `tests/test_mqtt_goodbye.py:test_an_unconfirmed_goodbye_is_logged_and_still_disconnects`
5. `stop` without a goodbye only disconnects and stops. `tests/test_mqtt_goodbye.py:test_stop_without_a_goodbye_only_disconnects`

## 4. Parameters and decisions

- Order publish, then disconnect, then loop_stop: paho's docs say `loop_stop` does not guarantee queued packets are sent and the will is not sent on a clean disconnect.
- The goodbye wait is bounded (`GOODBYE_TIMEOUT_S`, 2 s) so a dead broker cannot hang the shutdown.

## 5. What breaks

- Someone sets the will back to OFFLINE: step 2 fails.
- Someone swaps `disconnect` and `loop_stop`, or drops the goodbye: step 3 fails.
- What these tests do not prove: a real broker keeping the retained message. `tests/test_vda5050_e2e.py` checks that with an in-memory broker; a live Mosquitto check is step 6.

## 6. Diagram

```mermaid
flowchart LR
    A[fake paho] --> B[MqttLink]
    B -->|will_set CONNECTION_BROKEN| A
    C["stop(goodbye)"] --> B
    B -->|publish OFFLINE retained| A
    B -->|wait max 2 s| D{confirmed?}
    D -->|no| E[log warning]
    D -->|yes| F[disconnect]
    E --> F
    F --> G[loop_stop]
```
