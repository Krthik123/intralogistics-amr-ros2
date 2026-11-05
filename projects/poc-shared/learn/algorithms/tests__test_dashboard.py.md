# Algorithm card: tests/test_dashboard.py

## 1. Purpose

Tests every dashboard endpoint with FastAPI's TestClient and an in-memory fake feed, so the endpoints are proven without a broker, and checks the AMR order against the official schema.

## 2. Inputs and outputs

- Input: the app from `create_app(feed=FakeFeed())`, HTTP requests built by the test, and the state the bridge builds for the status test.
- Output: pass or fail per endpoint; the FakeFeed records every publish so the test reads the exact topic and payload.

## 3. Algorithm

1. Run the app inside `with TestClient(app)`, which starts and stops the lifespan; the test checks the feed was started once and stopped once. `tests/test_dashboard.py:test_lifespan_starts_and_stops_the_feed`
2. Fetch the page and check it is HTML with the two form titles. `tests/test_dashboard.py:test_index_page_is_served`
3. Fetch the config and compare the part names and destinations with `poc1_types.py`, and the robot fields with decisions.yaml. Nothing is typed twice. `tests/test_dashboard.py:test_config_lists_parts_destinations_and_links`
4. Post a POC1 order and check the exact keys published on `omnisort/order`, the source "dashboard", and that the id in the response equals the one published. `tests/test_dashboard.py:test_poc1_order_is_published_in_the_contract_format`
5. Post bad POC1 text (too short, too long, empty) and check 422 and nothing published. `tests/test_dashboard.py:test_poc1_order_with_bad_text_is_refused`
6. Post an AMR order and validate the published payload against the official order schema. `tests/test_dashboard.py:test_amr_order_is_published_and_matches_the_official_schema`
7. Post bad station lists (none, eleven, a string x, x out of range, no body) and check 422 with nothing published. `tests/test_dashboard.py:test_amr_order_with_bad_stations_is_refused`
8. Feed the status a state built by the real bridge, validate it, and check the summary has the chosen fields with the right values. `tests/test_dashboard.py:test_status_summarises_the_robot_state_from_the_bridge`
9. Check the status with no state and no broker: robot and POC1 state are None, broker not connected. `tests/test_dashboard.py:test_status_without_a_robot_state_or_broker`
10. Check the connection text and the metrics per source come through unchanged. `tests/test_dashboard.py:test_status_reports_connection_state_when_the_message_exists`, `tests/test_dashboard.py:test_metrics_are_returned_per_source`

## 4. Parameters and decisions

- Test values: order texts, station coordinates. They are examples, not decisions.
- The expected robot fields come from decisions.yaml (P2-6), so changing Karthik's list keeps the test honest.

## 5. What breaks

- An endpoint that returns 200 for a bad body: the 422 tests fail.
- The published topic name wrong: the publish tests read the topic and fail, which catches a typo in the route.
- The fake feed hiding a real bug: the real MQTT feed is only checked by the end-to-end run on the PC; say so when reporting.
- A status summary that drops the battery: the status test fails on the missing key.

## 6. Diagram

```mermaid
flowchart LR
    A[TestClient] -->|requests| B[create_app]
    B --> C[FakeFeed]
    C -->|records publishes| D[assertions]
    E[VdaBridge snapshot] -->|state| C
    B -->|JSON| D
```
