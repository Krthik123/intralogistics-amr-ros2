# Algorithm card: join/join_messages.py

## 1. Purpose

This file is the single place where the two sides of the join (the AMR at the arm station, and the arm station) agree on what a hand-off message looks like. It builds the order the AMR sends, the state the station reports back, checks both against the contract, and reads which side moves first. It opens no network connection.

## 2. Inputs and outputs

- Inputs: an order id (text), the order text (plain words, for example "red parts to tray A"), a source ("amr" or "dashboard"), a time in ISO 8601 UTC ending in Z, a station status word, and the retry count (integer, zero or more).
- Inputs read from disk at import: `contracts/mqtt_topics.json` (field names, allowed status words, broker host and port) and `contracts/decisions.yaml` (key `j1_hand_off_order`).
- Outputs: plain dictionaries with the exact field names of the contract. The order has 4 fields (order_id, text, source, sent_at). The state has 5 (order_id, status, sub_task, retries, updated_at). Nothing is sent by this file.
- Units: time in seconds since the Unix epoch, shown as UTC text; no physical units.

## 3. Algorithm

1. At import (module level, not a function), read the topic contract and the decision file once, so every later call uses the same values. The decision value is then looked up from that copy when needed. `join/join_messages.py:hand_off_order`
2. To make a timestamp, take the current UTC clock and format it as year-month-day, T, hour:minute:second, Z. Every message uses this one format. `join/join_messages.py:utc_now_iso`
3. Build the AMR's order: fill the four fields, with source fixed to "amr", and check it before returning. `join/join_messages.py:build_amr_order`
4. Check an order: the field set must be exactly the four names, order_id and text must not be blank, source must be one of the two allowed values, and sent_at must parse as a real UTC time. Any failure raises an error that names the field. `join/join_messages.py:validate_order`
5. Check that a timestamp really is UTC: it must end in Z, and then it must parse once Z is turned into +00:00. `join/join_messages.py:_check_iso_utc`
6. Build the station's state: reject any status word not in the contract list and any negative retry count, then fill the five fields. `join/join_messages.py:build_station_state`
7. Read the hand-off rule from the decision file and refuse any value outside the two allowed choices, so a typo in the decision file fails loudly at start-up. `join/join_messages.py:hand_off_order`
8. Decide whether the AMR may send its order yet. In the "AMR docks then sends" rule the answer is always yes once it is docked. In the "arm ready then AMR sends" rule the answer is yes only when the last retained state is idle and was announced by the station's own id. `join/join_messages.py:may_send_order`

## 4. Parameters and decisions

- `j1_hand_off_order` in `contracts/decisions.yaml`: one of `amr_docks_then_sends_order` (default, the AMR sends as soon as it is docked) or `arm_ready_then_amr_sends` (the AMR waits for the station's idle announcement). Karthik decides this in block J1; the coder's default is the first choice.
- `READY_ORDER_ID = "arm-station"`: the order id the station uses in its idle announcement, because no order exists yet. Coder's choice.
- `STATE_STATUSES`: the seven status words, copied from the contract text. A test checks that the two lists are equal.
- Broker host and port come from `mqtt_topics.json`, not from this file.

## 5. What breaks

- A wrong `sent_at` (no Z, or a local time with no zone): the dashboard sorts messages by the wrong time, and the validator refuses the order, so the AMR gets no done and the mission waits.
- A status word missing from `STATE_STATUSES`: the station cannot publish it, and the dashboard never shows that step.
- `j1_hand_off_order` typed wrongly: `hand_off_order` raises at start-up. This is intended; a silent default would hide Karthik's choice.
- `arm_ready_then_amr_sends` used while the station is not running: `may_send_order` returns False forever and the AMR never sends. Check the retained idle message on omnisort/state first.
- Source mixed up ("dashboard" on an AMR order): the POC1 loop takes the order instead of the arm station, and the tote is never loaded.

## 6. Diagram

```mermaid
flowchart LR
    A[AMR docked] --> B{hand-off rule}
    B -- amr_docks_then_sends --> C[build_amr_order]
    B -- arm_ready_then_amr_sends --> D{retained idle seen?}
    D -- yes --> C
    D -- no --> E[wait]
    C --> F[validate_order]
    F --> G[omnisort/order]
    H[station result] --> I[build_station_state]
    I --> J[omnisort/state]
```
