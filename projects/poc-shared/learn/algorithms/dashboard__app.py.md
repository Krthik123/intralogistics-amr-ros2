# Algorithm card: dashboard/app.py

## 1. Purpose

The FastAPI web server behind the dashboard page: it accepts a POC1 order (plain words) and an AMR order (stations), and returns the latest robot state, the POC1 state and the metrics to the page.

## 2. Inputs and outputs

- HTTP in: `POST /api/orders` with `{"text": "..."}`, 3 to 300 characters. `POST /api/amr/orders` with `{"stations": [{"x", "y", "theta"}]}`, 1 to 10 stations, x and y between -500 and 500 metres, theta between -2π and 2π radians.
- HTTP out: `GET /` (the HTML page), `GET /api/config` (part names, destinations, robot fields, links), `GET /api/status` (broker connected yes or no, robot summary, connection text, POC1 state), `GET /api/metrics` (the latest metrics for each source, poc1 and poc2).
- MQTT out (through the feed): `omnisort/order` with order_id, text, source "dashboard", sent_at (UTC); and the VDA 5050 order for the AMR, built by `messages.build_order`.
- Start-up: uvicorn runs `app` (the module-level app) on port 8000 from decisions.yaml.

## 3. Algorithm

1. Put the shared folders on the import path (this folder, contracts, and the ROS package source) so the names in `poc1_types.py` and `amr_vda5050` import without installing anything. `dashboard/app.py:create_app`
2. Read the robot fields the page shows from decisions.yaml, decision P2-6. A name that is not one of the five known fields stops start-up, so a typo cannot silently hide a value. `dashboard/app.py:robot_fields`
3. Check the three POC1 topics exist in `mqtt_topics.json`, then create the feed (the real MQTT feed, or a test fake). `dashboard/app.py:create_app`
4. Run the feed inside the server's start and stop: connect when the server starts, close the connection when it stops. `dashboard/app.py:create_app`
5. Validate request bodies with the pydantic models: text length, station count, and finite numbers in range. A bad body is answered with HTTP 422 before any code runs. `dashboard/app.py:PocOneOrderIn`, `dashboard/app.py:StationIn`, `dashboard/app.py:AmrOrderIn`
6. For a POC1 order, make a UUID as order_id, stamp the UTC time and publish it on `omnisort/order` with QoS 1. The order goes out with status 202 (accepted, not yet done). `dashboard/app.py:create_app`
7. For an AMR order, turn each station into a `Pose` and call `build_order` from the bridge package, so the dashboard uses exactly the bridge's message format. A ValueError becomes HTTP 422. `dashboard/app.py:create_app`
8. For the status, take the latest VDA 5050 state and keep only the chosen fields: position (x, y, theta, localized), battery percent, action statuses, errors, driving. `dashboard/app.py:summarize_robot`
9. Serve the metrics, one entry per source, and whether the broker is connected, so the page can show a stale state honestly. `dashboard/app.py:create_app`
10. Serve the one HTML page from disk, so the page needs no build step. `dashboard/app.py:create_app`

## 4. Parameters and decisions

- Port 8000 and the links: from decisions.yaml section b6 (coder's defaults).
- Robot fields: decision P2-6, `[position, battery_percent, action_status, errors]` as set by the coder; Karthik may change the list.
- Limits: 300 characters for a POC1 order, 10 stations per AMR order, ±500 m, ±2π radians. Chosen by the coder to keep an order small and the map in range.

## 5. What breaks

- A station given in degrees instead of radians: theta of 90 would be read as 90 radians, about 14 turns; the robot turns the wrong way and may fail the goal.
- The field list decision naming an unknown field: start-up stops with a message, instead of the page showing nothing for a robot value.
- Publishing before the broker connects: paho queues the message only while connected; with the broker down the order is lost and the response still says 202. The page shows "not connected" next to it. This is a known gap.
- The feed not stopped on shutdown: the process keeps its thread and the broker sees a dirty disconnect, so the last will fires.
- Two uvicorn workers: each gets its own feed and its own counter, so headerIds repeat across workers. Run one worker.

## 6. Diagram

```mermaid
flowchart LR
    A[Browser page] -->|POST order| B[create_app routes]
    B --> C[pydantic check]
    C -->|POC1| D[omnisort/order]
    C -->|AMR| E[build_order]
    E --> F[uagv order topic]
    G[MQTT feed] --> H[GET status and metrics]
    H --> A
```
