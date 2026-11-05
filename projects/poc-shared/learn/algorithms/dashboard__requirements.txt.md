# Algorithm card: dashboard/requirements.txt

## 1. Purpose

Lists the runtime packages the dashboard and the bridge's MQTT code need, each with an exact version, so every install gets the same code.

## 2. Inputs and outputs

- Input: read by `pip install -r requirements.txt` (run inside the Python 3.12 venv).
- Output: installed packages: fastapi, uvicorn, paho-mqtt, PyYAML.

## 3. Algorithm

1. Pin fastapi 0.162.0: the web framework. The dashboard uses its routing, the pydantic validation and the lifespan hook. `dashboard/app.py:create_app`
2. Pin uvicorn 0.54.0: the server that runs the app on port 8000. `dashboard/app.py:create_app`
3. Pin paho-mqtt 2.2.0: the MQTT client; version 2.x uses the callback signature with reason codes that `MqttFeed` relies on. `dashboard/mqtt_feed.py:MqttFeed._handle_connect`
4. Pin PyYAML 6.0.3: reads decisions.yaml. `dashboard/app.py:robot_fields`

## 4. Parameters and decisions

- The four pins are the newest releases checked on 2026-11-05 (pip index). Chosen by the coder.

## 5. What breaks

- Installing without the pins: a newer paho 3.x could change the callback signature and the feed would fail at connect with a TypeError.
- FastAPI older than 0.100: pydantic v1 syntax; the models would not validate the same way.
- PyYAML missing: the app fails at import with ModuleNotFoundError before it starts.

## 6. Diagram

```mermaid
flowchart LR
    A[requirements.txt] --> B[pip install in venv]
    B --> C[fastapi and uvicorn]
    B --> D[paho-mqtt]
    B --> E[PyYAML]
    C --> F[dashboard runs]
    D --> F
    E --> F
```
