# Algorithm card: ros2_ws/src/amr_vda5050/amr_vda5050/bridge.py

## 1. Purpose

The bridge's brain: accepts orders and instant actions from the fleet, hands one station at a time to the robot's navigation, and keeps the state the fleet sees up to date. It never drives the robot itself.

## 2. Inputs and outputs

- Input from MQTT: raw bytes on the `order` and `instantActions` topics (JSON, VDA 5050 3.0.0).
- Input from ROS (through `ros_node.py`): the pose (x, y in metres, theta in radians), the battery (percent 0 to 100, charging flag), "goal reached" or "goal failed" for a station id, and "driving" yes or no.
- Output to the ROS side: one `NodeGoal` at a time (station id, x, y, theta), and two one-shot flags: cancel requested, pause requested.
- Output to MQTT: state messages (on every event, and on the timer in `ros_node.py`) and the online connection message, retained.

## 3. Algorithm

1. Decode an incoming message. Bad JSON becomes a `messageError` warning in the state, never an exception, because one bad message must not stop the bridge. `ros2_ws/src/amr_vda5050/amr_vda5050/bridge.py:VdaBridge.handle_message`
2. Route the message by topic: the order topic goes to the order handler, the instantActions topic to the instant action handler. `ros2_ws/src/amr_vda5050/amr_vda5050/bridge.py:VdaBridge.handle_message`
3. Check the order (types, version, and that it is for this robot's manufacturer and serial number, in `messages.py`). Every refusal names the orderId and orderUpdateId in errorReferences, because order.schema says a rejected orderUpdateId "shall be passed in the rejection message". The same orderId with an orderUpdateId that is not higher is refused, so a repeated (duplicate) message is not run twice. A different orderId while stations are still pending is refused, so a second order cannot cut in front of the first. `ros2_ws/src/amr_vda5050/amr_vda5050/bridge.py:VdaBridge.handle_order`
4. Keep only the released nodes, sorted by sequenceId, and refuse the order if one has no position, has no station left, or carries node or edge actions. Actions are refused because this bridge does not run them, and reporting them as done would be a lie. `ros2_ws/src/amr_vda5050/amr_vda5050/bridge.py:VdaBridge.handle_order`
5. Accept the order: for a new order, reset the last node; for an update, drop the stations already passed (sequenceId at or below the last node). Clear the old order errors and set the robot's driving flag from whether stations remain. `ros2_ws/src/amr_vda5050/amr_vda5050/bridge.py:VdaBridge._accept_locked`
6. Hand out the next station once. `take_next_goal` marks the head of the queue as sent, so a second call returns nothing until the station is reached or fails. This stops the navigation from being sent the same goal twice. `ros2_ws/src/amr_vda5050/amr_vda5050/bridge.py:VdaBridge.take_next_goal`
7. Mark a station reached only when its id is the head of the queue. A late report for an earlier station is ignored. Remove the station, record it as lastNodeId, drop the edges that led to it, and stop driving when the queue is empty. `ros2_ws/src/amr_vda5050/amr_vda5050/bridge.py:VdaBridge.on_goal_reached`
8. On a failed goal, add a CRITICAL error that names the nodeId and clear the queue. The mission node (card B5) decides retries; the bridge only reports, because retrying here would hide the failure from the fleet. `ros2_ws/src/amr_vda5050/amr_vda5050/bridge.py:VdaBridge.on_goal_failed`
9. For instant actions, run cancelOrder (clears the queue and raises a cancel flag for the ROS side), startPause (sets `paused`, stops driving, raises a pause flag so the ROS side cancels its Nav2 goal, and keeps the order) and stopPause (clears `paused`; the station that was interrupted is handed out again). This follows VDA 5050 3.0.0 section 6.2.3: startPause "Activates the pause mode", stopPause "Deactivates the pause mode. Movement and all other actions will be resumed (if any)". A second startPause or a stopPause with no pause changes nothing. While paused, no station is handed out, and an order that arrives is accepted but waits. clearInstantActions empties instantActionStates (state.schema: they "are kept in the state until restart or action clearInstantActions is executed") and records itself FINISHED. Any other action is reported FAILED with one instantActionError warning (the newest, naming its actionId), not one per action forever. Each action's result is kept in instantActionStates. `ros2_ws/src/amr_vda5050/amr_vda5050/bridge.py:VdaBridge.handle_instant_actions`, `VdaBridge._start_pause_locked`, `VdaBridge._stop_pause_locked`
10. The ROS side reads each flag once; reading clears it, so one cancel (or one pause) stops one navigation goal. `ros2_ws/src/amr_vda5050/amr_vda5050/bridge.py:VdaBridge.take_cancel_request`, `VdaBridge.take_pause_request`
11. Store the pose and battery from ROS, and keep warnings (for example "no battery reading") until they are cleared. `ros2_ws/src/amr_vda5050/amr_vda5050/bridge.py:VdaBridge.on_pose`
12. Build a state from the current status and publish it on the state topic. Every change ends in one publish, so the fleet never sees a half-updated state. `ros2_ws/src/amr_vda5050/amr_vda5050/bridge.py:VdaBridge._publish_state_locked`
13. Use one re-entrant lock for all of it. The MQTT thread and the ROS thread both call in, and a re-entrant lock lets a locked method call another locked method without deadlock. `ros2_ws/src/amr_vda5050/amr_vda5050/bridge.py:VdaBridge.__init__`
14. Connection messages, three of them, as VDA 5050 3.0.0's connection.schema asks: ONLINE (retained) once the broker accepts the connection; CONNECTION_BROKEN as the last will the broker sends if the robot drops off; OFFLINE, which the bridge sends itself on an orderly shutdown because the broker sends no will on a clean disconnect. `ros2_ws/src/amr_vda5050/amr_vda5050/bridge.py:VdaBridge.connection_will`, `VdaBridge.connection_goodbye`, `VdaBridge.announce_online`

## 4. Parameters and decisions

- SUPPORTED_INSTANT_ACTIONS: cancelOrder, startPause, stopPause and clearInstantActions. Coder's choice for the POC; anything else is FAILED on purpose. The pause meanings are the standard's, not a choice (fixed 2026-11-29, Q26; before that the bridge had them backwards).
- Node actions: none supported. An order with actions is refused.
- The retry rule when a goal fails is not here: it is Karthik's decision p2_4_mission_retry_rule (max_retries 2, then abort_and_report), applied in the mission node (card B5).
- The state interval (state_interval_s) comes from `config.py`, not from this file.

## 5. What breaks

- The queue lets a goal be sent twice (for example the flag is not set): the robot drives to the same station twice and the fleet's state shows the wrong progress.
- A reached report accepted out of order (no id check): the bridge would skip a station the robot never visited; the fleet would believe the robot is further along than it is.
- A second order accepted while the first runs: two paths are mixed on one robot; the robot takes the stations of both.
- An orderUpdateId that is not checked: a stale update rolls the robot back to an old route.
- The lock removed: the MQTT thread and the ROS thread write the same list at once, and the state can show a station as done before it is removed.
- startPause that clears the queue: the robot would forget the order; this code keeps the queue and only stops driving.
- A pause that leaves the head station marked as sent: after stopPause nothing would be handed out and the robot would stand still on its order forever (the bug before Q26); `_start_pause_locked` resets the sent mark.
- The two meanings swapped: a fleet manager's pause would be ignored (FAILED) and its resume would stop the robot.
- A new instantActionError per unsupported action: after a shift the errors list holds hundreds of stale warnings, and "All active errors" (state.schema) is no longer true (fixed in Q27).
- A failed goal that the bridge retries on its own: it hides the failure from the fleet and from the mission node's retry count.

## 6. Diagram

```mermaid
flowchart TD
    A[MQTT order] --> B[handle_order]
    B -->|refused| E[error in state]
    B -->|accepted| C[pending station queue]
    C --> D[take_next_goal]
    D --> F[ROS drives to station]
    F -->|reached| G[on_goal_reached]
    F -->|failed| H[on_goal_failed]
    G --> C
    H --> E
    A2[MQTT instantActions] --> I[cancelOrder]
    I --> C
    A2 --> P[startPause: paused]
    P -->|stopPause| D
```
