# Algorithm card: ros2_ws/src/amr_vda5050/amr_vda5050/mqtt_link.py

## 1. Purpose

Connects the bridge to the MQTT broker: subscribes to the two command topics, publishes messages, and tells the broker what to say if the robot disappears.

## 2. Inputs and outputs

- Input: the `BridgeConfig` (broker host 127.0.0.1, port 1883, the topic names), and the bridge's callbacks.
- Input from the bridge: a payload dictionary and a retain flag for each publish.
- Output to the bridge: raw message bytes and the topic name for each message received.
- Output to the broker: JSON text at QoS 1 (at least once), plus the last-will message that the broker sends if the robot's connection breaks.

## 3. Algorithm

1. Build the client with the identity in its name, so two robots on one broker do not kick each other off. `ros2_ws/src/amr_vda5050/amr_vda5050/mqtt_link.py:MqttLink.__init__`
2. Set the last will before connecting. The broker keeps this message and publishes it, retained, when the robot's connection breaks without a goodbye. The will says CONNECTION_BROKEN, as VDA 5050 3.0.0's connection.schema requires, so the fleet sees "connection lost" instead of a stale ONLINE. `ros2_ws/src/amr_vda5050/amr_vda5050/mqtt_link.py:MqttLink.__init__`
3. Connect without waiting. `connect_async` starts the connection and the background thread; if the broker is down, the client retries by itself. `ros2_ws/src/amr_vda5050/amr_vda5050/mqtt_link.py:MqttLink.start`
4. When the broker accepts the connection, subscribe to the order and instantActions topics again. Subscriptions do not survive a reconnect by themselves, so they are renewed on every connect. Then publish ONLINE. A refused connection is logged and nothing is subscribed. `ros2_ws/src/amr_vda5050/amr_vda5050/mqtt_link.py:MqttLink._handle_connect`
5. Hand each incoming message to the bridge, unchanged. Parsing is the bridge's job. `ros2_ws/src/amr_vda5050/amr_vda5050/mqtt_link.py:MqttLink._handle_message`
6. Encode a payload as JSON and publish it at QoS 1, with the retain flag the caller gave. The state is not retained; the connection is. `ros2_ws/src/amr_vda5050/amr_vda5050/mqtt_link.py:MqttLink.publish`
7. On shutdown, publish the goodbye (OFFLINE, retained) and wait for it at most 2 s, then disconnect, then stop the background thread. The broker does not send the last will on a clean disconnect (paho docs), so without the goodbye the retained ONLINE would stay and the next run's dashboard would read it as live. A goodbye the broker did not confirm is logged as a warning; the disconnect still happens. `ros2_ws/src/amr_vda5050/amr_vda5050/mqtt_link.py:MqttLink.stop`

## 4. Parameters and decisions

- QoS 1 for every topic: "at least once" delivery, as in `mqtt_topics.json`. Duplicates are possible; the bridge's orderUpdateId check makes a duplicate order harmless.
- KEEPALIVE_S 60: seconds between the client's pings; the broker drops a silent client after about 1.5 times this.
- GOODBYE_TIMEOUT_S 2.0: the longest shutdown waits for the broker to confirm OFFLINE.
- Broker address: from `mqtt_topics.json` through `config.py`.

## 5. What breaks

- No last will: the broker never says the robot is gone; the dashboard keeps showing ONLINE after a crash.
- No subscription renewal on connect: after a broker restart the robot stops listening and orders vanish with no error.
- No goodbye on a clean stop: the retained ONLINE outlives the robot; a demo that reuses the broker sees ONLINE before its own bridge starts (`tests/test_mqtt_goodbye.py` pins the goodbye).
- Retain flag wrong on the connection message: a new dashboard would not see the robot's status until the next connect.
- A broker on the wrong port: `connect_async` keeps retrying, the bridge publishes nothing, and the dashboard shows "not connected".
- Two robots with the same client id: the broker disconnects one of them every time the other connects.

## 6. Diagram

```mermaid
sequenceDiagram
    participant R as Robot bridge
    participant B as Broker
    R->>B: connect with last will (CONNECTION_BROKEN, retained)
    B-->>R: accepted
    R->>B: subscribe order and instantActions
    R->>B: publish ONLINE (retained)
    B-->>R: order message
    R->>B: publish state (QoS 1)
    R->>B: on shutdown: publish OFFLINE (retained), then disconnect
```
