# Algorithm card: ros2_ws/src/amr_vda5050/amr_vda5050/config.py

## 1. Purpose

Reads the shared settings the bridge and the dashboard need (topic names, robot identity, timing, links) from the two contract files, so no value is typed twice.

## 2. Inputs and outputs

- Input: `projects/poc-shared/contracts/mqtt_topics.json`, a text file with the broker address and the topic templates such as `uagv/v3/<manufacturer>/<serial>/state`.
- Input: `projects/poc-shared/contracts/decisions.yaml`, section `b6_bridge_and_dashboard`: manufacturer (text), serial_number (text), state_interval_s (seconds, above 0), dashboard_port (integer), foxglove_url and rerun_url (text).
- Input: the environment variable `POC_SHARED_DIR` (a folder), optional, used when the package is installed away from the repo.
- Output: one `BridgeConfig` object. It holds the identity words, the state interval in seconds, the broker host and port (127.0.0.1 and 1883), and `topics`: the four full names the bridge uses, for example `uagv/v3/OmniSortLab/amr-01/order`.

## 3. Algorithm

1. Find the shared folder. If `POC_SHARED_DIR` is set, use it. Otherwise walk up the folders above this file until one contains `projects/poc-shared/contracts/decisions.yaml`. Stop with an error if neither works, so a wrong install cannot run with empty settings. `ros2_ws/src/amr_vda5050/amr_vda5050/config.py:find_poc_shared`
2. Read `mqtt_topics.json` as one dictionary: the broker block and every topic template. `ros2_ws/src/amr_vda5050/amr_vda5050/config.py:load_mqtt_topics`
3. Read `decisions.yaml` as one dictionary and take the b6 section. Stop if it is missing. `ros2_ws/src/amr_vda5050/amr_vda5050/config.py:load_decisions`
4. Check that the manufacturer and the serial number are one MQTT topic word. MQTT reads "/" as a level separator, and "+" and "#" as wildcards, so any of them would move the robot onto another topic. `ros2_ws/src/amr_vda5050/amr_vda5050/config.py:_check_topic_word`
5. Check that the state interval is above zero. Zero would mean "publish as often as the loop runs". `ros2_ws/src/amr_vda5050/amr_vda5050/config.py:load_bridge_config`
6. For each of the four VDA kinds (order, instantActions, state, connection), find its template and replace `<manufacturer>` and `<serial>` with the identity. A missing template stops start-up. `ros2_ws/src/amr_vda5050/amr_vda5050/config.py:resolve_topic`
7. Put everything in one frozen `BridgeConfig` object, which the bridge, the MQTT link and the dashboard receive. Nothing reads the files after this. `ros2_ws/src/amr_vda5050/amr_vda5050/config.py:BridgeConfig`

## 4. Parameters and decisions

- manufacturer, default `OmniSortLab`: the first word of every topic and the `manufacturer` field. Set in decisions.yaml section `b6_bridge_and_dashboard`. Chosen by the coder, not Karthik.
- serial_number, default `amr-01`: the second word of every topic. Same section, coder's choice.
- state_interval_s, default 1.0 seconds: how often the bridge publishes state, besides each event. Same section.
- dashboard_port, default 8000: the port uvicorn listens on. Same section.
- foxglove_url, default `ws://localhost:8765`: the port 8765 is the default of foxglove_bridge. rerun_url, default `http://localhost:9090`: the default web port of the rerun viewer. Both checked on the official docs on 2026-11-05.
- broker host and port: from `mqtt_topics.json`, 127.0.0.1 and 1883.

## 5. What breaks

- Manufacturer or serial with a "/" in it: the robot publishes its state on a topic the fleet does not read. The messages vanish and nothing reports an error.
- A "+" or "#" in the identity: the topic becomes a wildcard, so the robot could receive orders meant for other robots.
- State interval of 0 or below: the bridge would publish state on every loop pass, which floods the broker and the dashboard.
- A topic template missing from `mqtt_topics.json`: the bridge stops at start-up and names the template, instead of publishing to a wrong topic later.
- `POC_SHARED_DIR` pointing at the wrong folder: start-up stops with FileNotFoundError.
- A wrong broker port: the bridge retries forever and the dashboard shows "not connected". Check `mqtt_topics.json` first.

## 6. Diagram

```mermaid
flowchart LR
    A[POC_SHARED_DIR or search upward] --> B[mqtt_topics.json]
    A --> C[decisions.yaml b6 section]
    C --> D[check identity words]
    B --> E[fill manufacturer and serial]
    D --> E
    E --> F[BridgeConfig]
```
