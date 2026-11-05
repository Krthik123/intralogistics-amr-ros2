# Algorithm card: projects/poc-shared/mosquitto/mosquitto.conf

## 1. Purpose

Configure the MQTT broker (the message post office that the POC1 loop, the POC2 bridge and the dashboard publish and subscribe through). The config decides which port it listens on, whether anyone may connect without a password, and whether retained messages are kept on disk.

## 2. Inputs and outputs

- Input: client connections on TCP port 1883 (MQTT).
- Output: messages routed from publishers to subscribers, and the last retained message for each topic (for example `omnisort/state`, `dashboard/metrics`, the `connection` topics), kept in memory.
- Units: port number; message size limits are the Mosquitto defaults.

## 3. Algorithm

1. Open one listener on port 1883 on all container interfaces. Without an explicit listener, Mosquitto 2 accepts only local clients, so the explicit line is required. `tools/check_stack_files.py:check_mosquitto`
2. Allow anonymous clients. The compose file publishes the port only on loopback, so the trust boundary is the PC itself. `tools/check_stack_files.py:check_mosquitto`
3. Turn persistence off: retained messages live in memory and vanish on restart. The state is rebuilt as the programs publish again. `tools/check_stack_files.py:check_mosquitto`
4. Log errors, warnings and notices to standard output, so `docker compose logs broker` shows connects and disconnects. `tools/check_stack_files.py:check_mosquitto`
5. Matching is done by the broker for every publish: each subscriber whose filter matches the topic gets a copy. The `+` and `#` wildcards in filters are handled here, not in this file. Named here for Karthik.

## 4. Parameters and decisions

- `listener 1883`, `allow_anonymous true`, `persistence false`: coder defaults for a local stack; the plan's gotcha list says anonymous only on loopback.
- No decision value lives here.

## 5. What breaks

- `listener` line missing: connections from another container are refused; the default only accepts localhost inside the container, so the other services cannot reach it.
- `allow_anonymous true` with the port published on `0.0.0.0`: anyone on the network can publish orders to the AMR. The compose file prevents this.
- `persistence true` without a volume: the setting has no effect and retained states are lost on restart.
- A retained message left from a test: a new dashboard sees an old order state until the program publishes again.

## 6. Diagram

```mermaid
flowchart LR
    A[POC1 loop publishes] --> B[broker listener 1883]
    C[POC2 bridge publishes] --> B
    B --> D[retained in memory]
    B --> E[dashboard subscribes]
    B --> F[log to stdout]
```
