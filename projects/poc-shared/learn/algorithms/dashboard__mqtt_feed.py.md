# Algorithm card: dashboard/mqtt_feed.py

## 1. Purpose

Keeps a live copy, in memory, of the latest message on each topic the dashboard shows, and sends the dashboard's orders to the broker. It is the only part of the dashboard that talks MQTT.

## 2. Inputs and outputs

- Input from MQTT: JSON on four topics: `omnisort/state`, `dashboard/metrics`, the AMR state and the AMR connection (names from `mqtt_topics.json` through `config.py`).
- Input from the app: a topic, a payload dictionary and a retain flag to publish.
- Output to the app: the latest payload of a topic (a copy), all metrics keyed by their source ("poc1" or "poc2"), and a yes or no for "connected to the broker".

## 3. Algorithm

1. Create the MQTT client with a random id (dashboard plus 8 hex digits), so restarting the dashboard does not kick out another client. `dashboard/mqtt_feed.py:MqttFeed.__init__`
2. Start the connection in the background: `connect_async` starts it, `loop_start` runs the network loop in its own thread. The dashboard starts even when the broker is down. `dashboard/mqtt_feed.py:MqttFeed.start`
3. On a successful connect, subscribe to the four topics and set connected to true. On a refused connect, log it and stay disconnected. `dashboard/mqtt_feed.py:MqttFeed._handle_connect`
4. On disconnect, set connected to false, so the page shows the broker as lost. `dashboard/mqtt_feed.py:MqttFeed._handle_disconnect`
5. For each message, parse the JSON. Bad JSON is logged and dropped; a message that is not an object is ignored. `dashboard/mqtt_feed.py:MqttFeed._handle_message`
6. Store metrics under their `source` field, so the POC1 and POC2 numbers sit side by side. Store every other topic under its own name, so only the newest message is kept. `dashboard/mqtt_feed.py:MqttFeed._handle_message`
7. Read a copy under the lock. The page never holds a reference that the MQTT thread is writing to. `dashboard/mqtt_feed.py:MqttFeed.latest`, `dashboard/mqtt_feed.py:MqttFeed.metrics`
8. Publish a payload as JSON at QoS 1; the retain flag comes from the caller. `dashboard/mqtt_feed.py:MqttFeed.publish`
9. Stop: stop the thread and disconnect cleanly. `dashboard/mqtt_feed.py:MqttFeed.stop`

## 4. Parameters and decisions

- QoS 1 for everything, as in `mqtt_topics.json`.
- Keepalive 60 seconds (same as the bridge).
- No decision key: the broker address and the topic names come from the contracts.

## 5. What breaks

- A lock missing around the store: the page can read a half-written dictionary and show a mixed value; in practice a rare crash in the reader.
- Connected flag not reset on disconnect: the page shows "connected" for a robot that is gone. That is why the disconnect handler exists.
- Metrics stored under the topic name instead of the source: poc1 and poc2 overwrite each other on the page.
- Retain flag wrong on a state or metrics message: a new dashboard sees no value until the next publish.
- Subscriptions not renewed after reconnect: the page freezes on the last value with no error.

## 6. Diagram

```mermaid
flowchart LR
    A[Broker] -->|state, metrics, AMR state, connection| B[_handle_message]
    B -->|metrics by source| C[in-memory store]
    B -->|other topics by name| C
    D[app GET] --> E[latest or metrics copy]
    C --> E
    F[app POST] --> G[publish QoS 1]
    G --> A
```
