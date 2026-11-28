# Algorithm card: tests/test_vda5050_e2e.py

## 1. Purpose

Prove the step 6 chain works end to end before anything is installed: an order sent from the dashboard reaches the MQTT broker (the message post office), the VDA 5050 bridge takes it, and the ROS node hands Nav2 one station at a time; the robot's state comes back to the dashboard. Every message on the broker is checked against the official VDA 5050 3.0.0 schemas. Backlog job Q13, 2026-11-29.

## 2. Inputs and outputs

- Real code: `poc-shared/dashboard/app.py` (AMR order and status endpoints) and `mqtt_feed.py`, `amr_vda5050/bridge.py`, `mqtt_link.py`, `messages.py`, `config.py`, `ros_node.py` (its `_step` loop), and the contracts in `poc-shared/contracts/`.
- Fakes, in memory: one `FakeBroker` with paho-like clients (retained messages, exact-topic subscriptions, last will on a drop), just enough FastAPI and pydantic to import the dashboard, and a `FakeNavigator` in place of Nav2.
- Official schemas: `poc-shared/tests/data/vda5050-3.0.0/*.schema`.
- Output: 12 pytest results in under 1 s. No broker, no ROS, no simulator.
- Run: `python3 -m pytest projects/poc2-intralogistics-amr/tests/test_vda5050_e2e.py -q` from the repo root.

## 3. Algorithm

1. Put the fake modules in `sys.modules`, start the bridge node and the dashboard feed on one fresh fake broker. `tests/test_vda5050_e2e.py:system`
2. The bridge says ONLINE (retained) and the dashboard status shows it. `tests/test_vda5050_e2e.py:test_the_bridge_says_online_and_the_dashboard_sees_it`
3. Send a 3-station order through the dashboard endpoint; step the ROS loop: one Nav2 goal per station, in the map frame, right x, y and heading, the next only after the last succeeded; the state reports each node passed and ends with nothing left and not driving. `tests/test_vda5050_e2e.py:test_a_dashboard_order_reaches_nav2_one_station_at_a_time`
4. Pose and battery from the ROS topics reach the dashboard; a battery with no reading shows a warning, not 0 %. `tests/test_vda5050_e2e.py:test_pose_and_battery_from_ros_reach_the_dashboard`, `tests/test_vda5050_e2e.py:test_a_battery_without_a_reading_shows_a_warning_not_zero`
5. A cancelOrder from a master control cancels the Nav2 goal and clears the order; a new order is taken again. A failed goal ends the order with a CRITICAL error and no retry. A second order while one runs is refused. `tests/test_vda5050_e2e.py:test_cancel_order_from_master_control_stops_nav2_and_clears_the_order`, `tests/test_vda5050_e2e.py:test_a_failed_goal_ends_the_order_with_a_critical_error`, `tests/test_vda5050_e2e.py:test_a_second_order_while_one_runs_is_refused_and_shown`
6. A clean stop leaves OFFLINE retained; a new run replaces it with ONLINE; a kill leaves CONNECTION_BROKEN (the last will). `tests/test_vda5050_e2e.py:test_clean_shutdown_leaves_offline_and_a_crash_leaves_connection_broken`
7. What the test found: a dashboard heading past pi is sent as the same heading inside -pi..pi; an order with theta outside that range is refused; an instant action whose blockingType is not NONE is refused. `tests/test_vda5050_e2e.py:test_a_dashboard_heading_past_pi_is_sent_as_the_same_heading_inside_the_schema_range`, `tests/test_vda5050_e2e.py:test_an_order_with_theta_outside_the_schema_range_is_refused`, `tests/test_vda5050_e2e.py:test_an_instant_action_that_is_not_blocking_type_none_is_refused`
8. After each test, every VDA 5050 message the dashboard and the bridge put on the broker must pass its official schema (messages the test sends as "master-control" are broken on purpose and skipped). `tests/test_vda5050_e2e.py:every_vda_message_is_valid`

## 4. Parameters and decisions

- The fake broker delivers at once, in the same thread. The real paho client uses its own thread, so timing problems (two messages crossing) are not tested here.
- FastAPI is faked: the HTTP checks on the request body (station limits) are tested by `poc-shared/tests/test_dashboard.py`, which needs FastAPI (in the image, not on the PC).
- Station values (1, 2), (4.5, -1.5) and (0, 0) with headings 0, pi/2 and -pi are test data.

## 5. What breaks

- Someone removes the theta wrap in `build_order`: the heading test fails and the order fails the schema.
- Someone lets the bridge accept non-NONE instant actions again: the blocking-type test fails.
- A change that publishes a state or connection message outside the schema: the final schema check of every test fails, naming the field.
- What these tests do not prove: a real Mosquitto broker, real network timing, real Nav2 behaviour. That is step 6 on the PC (needs the image rebuilt with MQTT, Karthik's yes).

## 6. Diagram

```mermaid
flowchart LR
    D["dashboard POST /api/amr/orders"] -->|order| B[FakeBroker]
    B -->|order| L[MqttLink]
    L --> V[VdaBridge]
    V -->|next station| N["ros_node _step"]
    N -->|goToPose| F[FakeNavigator]
    F -->|succeeded or failed| N
    N --> V
    V -->|state, connection| B
    B -->|state| D
    B -.->|every message| S[official 3.0.0 schemas]
```
