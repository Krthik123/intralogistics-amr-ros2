# Algorithm card: mosquitto/mosquitto.conf

## 1. Purpose

Configures the MQTT broker that every part of the POC talks through: one listener on port 1883, anonymous clients allowed (this PC only), no stored messages.

## 2. Inputs and outputs

- Input: read by the Mosquitto 2 broker when it starts (in the Docker container from docker-compose, card B4).
- Output: a broker listening on port 1883 that accepts the bridge, the dashboard and the POC1 loop.

## 3. Algorithm

1. Open one listener on port 1883. Mosquitto 2 with no listener does not open a port by itself, so the explicit line is required. `mosquitto/mosquitto.conf`
2. Allow anonymous clients. Mosquitto 2 refuses clients without a login unless this is set. Safe here only because docker-compose publishes the port on 127.0.0.1 alone. `mosquitto/mosquitto.conf`
3. Turn persistence off: messages are not written to disk. The retained state is sent again by the bridge and the dashboard on every connect. `mosquitto/mosquitto.conf`
4. Log errors, warnings and notices to standard output, so `docker logs` shows connection events. `mosquitto/mosquitto.conf`

## 4. Parameters and decisions

- Port 1883: from `contracts/mqtt_topics.json`; it must match the broker block there.
- allow_anonymous true: a coder's choice for a local POC; not for a shared network.

## 5. What breaks

- Port in this file different from `mqtt_topics.json`: the bridge and the dashboard connect nowhere and keep retrying.
- docker-compose publishing on 0.0.0.0 with anonymous allowed: anyone on the network can send robot orders. Keep 127.0.0.1.
- Without `allow_anonymous true`: every client is refused with "not authorised"; the dashboard shows not connected.
- persistence on with retained messages: a stale ONLINE can survive a crash, which the will message is meant to prevent.

## 6. Diagram

```mermaid
flowchart LR
    A[mosquitto.conf] --> B[listener 1883]
    A --> C[allow_anonymous]
    A --> D[persistence off]
    B --> E[bridge and dashboard connect]
```
