# Algorithm card: tests/test_join_e2e.py

## 1. Purpose

This test plays the whole J1 hand-off in one process: a fake AMR docks and sends its order, the arm station hears it, loads the tote (with a fake arm, and once with the real MuJoCo placement), and replies done. It proves the messages, the retained state and the hand-off rule agree, without a broker, a robot or a PC.

## 2. Inputs and outputs

- Inputs: the module under test (`join_messages.py`, `station.py`), the topic contract JSON, the decision file, and for one test the MuJoCo package (version 3.17.0).
- Outputs: pytest results. A test passes only when every assertion holds; there is no printed report.
- Stand-ins: FakeBus replaces the broker (delivers each message at once, keeps the last retained message per topic, and round-trips every payload through JSON so a value that is not JSON fails here). FakeAmr replaces the docked AMR. FakeArm replaces the tote-loading arm and returns a fixed True or False, or raises.

## 3. Algorithm

1. The bus is the stand-in for the broker. A publish is turned into JSON and back, appended to a log, kept as the retained value when retain is true, and handed to each subscriber of that topic. `tests/test_join_e2e.py:FakeBus.publish`
2. A subscriber is a plain function registered under a topic name. `tests/test_join_e2e.py:FakeBus.subscribe`
3. The AMR stand-in asks the hand-off rule whether it may send, using the last retained state. If not, it sends nothing. If yes, it builds a valid order and publishes it. `tests/test_join_e2e.py:FakeAmr.dock_and_send`
4. The test builds the station with its fake arm, connects it to the bus on the order topic, and announces idle, in the same order the real station does at start-up. `tests/test_join_e2e.py:_run_station`
5. Happy path: the AMR sends one order; the state log must read idle, executing, done, the retained final state must carry the same order id, retries 0 and sub_task null, and the AMR must be allowed to leave. `tests/test_join_e2e.py:test_amr_order_gets_done_and_amr_may_leave`
6. Failure path: a False from the arm must end in failed, and the AMR must still be allowed to leave, so it never waits forever. `tests/test_join_e2e.py:test_failed_load_is_reported_as_failed`
7. Crash path: an exception inside the arm must still reach the AMR as failed, not as silence. `tests/test_join_e2e.py:test_crash_in_arm_still_reaches_the_amr_as_failed`
8. Dashboard path: an order with source "dashboard" must not load a tote and must return nothing. `tests/test_join_e2e.py:test_dashboard_order_is_ignored_by_the_station`
9. Bad-message path: an order with empty text is dropped before the arm is called, and only the idle state appears. `tests/test_join_e2e.py:test_bad_order_is_ignored_and_not_loaded`
10. Arm-ready path: before the station has announced idle, the AMR must send nothing; after the announcement, it must send and get done. `tests/test_join_e2e.py:test_arm_ready_hand_off_waits_for_idle_before_sending`
11. Contract check: the field names of the built order and state must equal the field lists in `mqtt_topics.json`; the order is not retained and the state is retained; the status words in the contract text equal `STATE_STATUSES`. `tests/test_join_e2e.py:test_order_payload_fields_match_the_contract`
12. Validation: a timestamp without Z, an unknown status word and an unknown source must each raise. `tests/test_join_e2e.py:test_validation_rejects_bad_values`
13. Decision: the hand-off value read from `decisions.yaml` must be one of the two allowed choices. `tests/test_join_e2e.py:test_hand_off_rule_is_read_from_decisions`
14. Real placement: with MuJoCo installed, the real station arm loads two totes in a row, and then a whole order runs through the bus and ends in done. The test is skipped when MuJoCo is missing. `tests/test_join_e2e.py:test_mujoco_station_places_tote_on_slot`
15. Rest check: a tote centred on the slot at rest height passes; one 20 cm off fails; one at floor height fails. `tests/test_join_e2e.py:test_rest_check_fails_when_tote_misses_the_slot`
16. Real MQTT: the station and a second paho client connect to an in-process amqtt broker on a free port. The AMR side waits for the retained idle, sends its order, and must see executing then done. This tests the real client wiring that the fake bus skips. The test is skipped when amqtt is not installed. `tests/test_join_e2e.py:test_real_paho_clients_over_in_process_broker`

## 4. Parameters and decisions

- The test order timestamp is fixed (2026-11-05T06:00:00Z) so the run is repeatable.
- The hand-off choice is not set in this file: the test covers both choices through its argument, and the default comes from `decisions.yaml`.
- No tolerance is set here; the rest check's tolerance is in `omnisort/station.py`.

## 5. What breaks

- FakeBus delivering synchronously hides a race that a real broker can show (a message arriving before a subscription is made). The PC check uses the real Mosquitto broker for that reason.
- A test that only checks the last message would miss a missing executing step; the test checks the whole status list.
- If the contract text for status words changes format, the parsing in the contract test fails loudly. That is intended.
- MuJoCo or amqtt missing: those tests are skipped, not failed. The PC check must show them run, not skipped.
- amqtt is a Python broker used only in tests, not the Mosquitto of the real demo; a pass here does not prove Mosquitto's config (card: the PC check).

## 6. Diagram

```mermaid
flowchart LR
    A[FakeAmr] -->|order| B[FakeBus]
    B -->|subscriber| C[ArmStation]
    C -->|executing done failed| B
    C --> D[FakeArm or MuJoCo arm]
    B -->|retained state| A
    E[assertions] --> B
```
