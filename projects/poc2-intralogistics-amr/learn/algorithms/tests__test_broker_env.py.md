# Algorithm card: tests/test_broker_env.py

## 1. Purpose

Prove that the bridge and the dashboard find the MQTT broker (the message post office both talk through) in the right place: inside the amr container, the `MQTT_HOST` / `MQTT_PORT` variables from `docker-compose.yml`; on the PC, the values in `mqtt_topics.json`. Before 2026-11-29 the file always won, and inside the container its `127.0.0.1` pointed at the container itself.

## 2. Inputs and outputs

- Input: `amr_vda5050/config.py` (`broker_address`, `load_bridge_config`), the real `projects/poc-shared/contracts/mqtt_topics.json` and `docker-compose.yml`, read only.
- Output: 18 pytest results in under 1 s. No ROS, no Docker, no broker.
- Run: `python3 -m pytest projects/poc2-intralogistics-amr/tests/test_broker_env.py -q` from the repo root.

## 3. Algorithm

1. Remove `MQTT_HOST` and `MQTT_PORT` from the test's environment, load the config, and expect the file's host and port. `tests/test_broker_env.py:test_env_unset_uses_the_file_values`
2. Set both variables and expect them to win. `tests/test_broker_env.py:test_env_set_wins_over_the_file`
3. Set only one of them and expect the other to come from the file. `tests/test_broker_env.py:test_only_host_set_keeps_the_file_port` and `tests/test_broker_env.py:test_only_port_set_keeps_the_file_host`
4. Empty or blank variables count as not set. `tests/test_broker_env.py:test_empty_variables_count_as_not_set`
5. A port that is not a whole number from 1 to 65535 stops start-up and the error names where it came from: the variable or the file. `tests/test_broker_env.py:test_bad_env_port_stops_start_up_and_names_the_variable` and `tests/test_broker_env.py:test_bad_file_port_stops_start_up_and_names_the_file`
6. An empty host everywhere stops start-up. `tests/test_broker_env.py:test_empty_host_everywhere_stops_start_up`
7. Compose still sets `MQTT_HOST=broker` for the amr service, because the override is useless without it. `tests/test_broker_env.py:test_compose_still_sets_mqtt_host_broker_for_the_amr_service`

## 4. Parameters and decisions

- Env beats file, not the other way round: the file is the shared contract (Flow 1 uses it, so it was not edited); the environment is per container. Decision: night round 3, job 6, 2026-11-29.
- Empty counts as not set: `MQTT_HOST=` in a compose file or shell usually means "nothing", and failing on it would block a run for no reason.
- `1883.5` and `True` are refused as ports: `int()` would quietly turn them into 1883 and 1.

## 5. What breaks

- Someone flips the order in `broker_address` (file first): tests 2 and 3 fail.
- Someone removes `MQTT_HOST=broker` from compose: the last test fails (and `tools/demo.sh` preflight refuses to start).
- What these tests do not prove: that the container can really reach `broker` on the compose network. That needs a live run (step 6).

## 6. Diagram

```mermaid
flowchart LR
    A[test env] -->|unset| B[load_bridge_config]
    A -->|MQTT_HOST, MQTT_PORT| B
    F[mqtt_topics.json] --> B
    B --> C{expected host, port?}
    G[bad port or empty host] --> D[broker_address]
    D -->|ValueError names source| E[pass]
    C -->|yes| E
    H[docker-compose.yml] -->|MQTT_HOST=broker present| E
```
