# Step 6 break-it labs: the VDA 5050 fleet order

**Written 2026-11-29 by night Flow 2 (Q15). NOT RUN live.** These labs need the image rebuilt with
paho-mqtt 2.x from pip (`pip install paho-mqtt==2.2.0`; the apt package `python3-paho-mqtt` is 1.6.1 and too old, `learn/STEP6-LIVE-CHECKLIST.md` 15-24; step 6, waits for Karthik's yes): today `vda_bridge` fails at import in the container.
The bridge-side results (what is accepted, refused or frozen) were checked by running the bridge core in plain
Python on the PC, no ROS and no broker; what the robot does is predicted from the files.

Words. **Broker** = the MQTT post office (Mosquitto, compose service `broker`). **Topic** = the address a message is
published to; here `uagv/v3/OmniSortLab/amr-01/<kind>`. **Retained** = the broker keeps the last message on a topic
and hands it to every new subscriber. **Instant action** = a VDA 5050 command done at once (`cancelOrder`, `startPause`, `stopPause`).

## Start the stack

Start T1 simulator, T2 localization and T3 Nav2 as in [README.md](README.md) (same `ROS_DOMAIN_ID`,
`GZ_PARTITION`, `$RUN` and `$ROS`). Then, in the same terminal setup:

```bash
export ROS_DOMAIN_ID=42 GZ_PARTITION=poc2-demo
COMPOSE="docker compose -f ../poc-shared/docker-compose.yml"
# The bridge reads /contracts (mounted by compose); POC_SHARED_DIR=/ points it there, as tools/demo.sh line 154 does.
# A function, not a string: the lab scripts SEND and STOP (below) travel as environment variables, so their own
# double quotes never clash with the bash -c "..." quotes (the quoting was checked on the PC without Docker).
bridge_run() {
  $COMPOSE run --rm -e ROS_DOMAIN_ID=$ROS_DOMAIN_ID -e GZ_PARTITION=$GZ_PARTITION -e POC_SHARED_DIR=/ \
    -e "SEND=${SEND:-}" -e "STOP=${STOP:-}" "${@:2}" amr bash -c "$1"
}
```

`bridge_run "<command>" [extra compose options]` runs one command in a fresh amr container on the same
domain and partition.

| Terminal | Command |
|---|---|
| T5 broker | `ROS_DOMAIN_ID=$ROS_DOMAIN_ID GZ_PARTITION=$GZ_PARTITION $COMPOSE up -d broker` (no ROS inside; the values are set only to keep every command the same shape) |
| T6 watch every VDA message | `ROS_DOMAIN_ID=$ROS_DOMAIN_ID GZ_PARTITION=$GZ_PARTITION $COMPOSE exec broker mosquitto_sub -v -t 'uagv/v3/#'` (the eclipse-mosquitto image ships `mosquitto_sub`; second-hand, check it) |
| T4 bridge | `bridge_run "$ROS && ros2 run amr_vda5050 vda_bridge"` (the labs replace this line) |

Send an order (T7). It is built with the bridge's own `build_order`, so it is valid VDA 5050 3.0.0, and published
with paho (in the image after the rebuild). The two stations are the step 4 factory stations (cnc_1_out -> line_in_mid):

```bash
export SEND='import json, sys, paho.mqtt.publish as pub
from amr_vda5050.config import load_bridge_config
from amr_vda5050.messages import HeaderCounter, Pose, build_order
c = load_bridge_config()
m = build_order(HeaderCounter(), c, sys.argv[1], 0, [Pose(-5.0, 4.45, 1.5708), Pose(-1.0, 3.55, -1.5708)])
if len(sys.argv) > 2 and sys.argv[2] == "with-action":
    m["nodes"][0]["actions"] = [{"actionId": "a1", "actionType": "pick", "blockingType": "HARD"}]
pub.single(c.topics["order"], json.dumps(m), qos=1, hostname=c.broker_host, port=c.broker_port)
print("sent", m["orderId"], "to", c.topics["order"])'
bridge_run "$ROS && python3 -c \"\$SEND\" lab-1"
```

Normal run, to compare with: T6 shows the order, then `state` once a second with `"driving": true` and two
`nodeStates`; the robot drives to the CNC pad, then the line pad; `nodeStates` empties, `"driving": false`.

---

## Lab 6.1 The robot listens on another address (wrong serial number)

**Break (T4, instead of the normal bridge line):** give the bridge a copy of the contracts with `serial_number: amr-02`.

```bash
bridge_run "$ROS && mkdir -p /tmp/lab_shared/contracts && cp /contracts/* /tmp/lab_shared/contracts/ && sed -i 's/^  serial_number: amr-01/  serial_number: amr-02/' /tmp/lab_shared/contracts/decisions.yaml && POC_SHARED_DIR=/tmp/lab_shared ros2 run amr_vda5050 vda_bridge"
```

Then send `lab-1` (T7 line; it reads the real contracts, so it goes to `amr-01`).

**What you will see (expected):** T6 shows the order on `.../amr-01/order` and the bridge's `state` and `connection`
on `.../amr-02/...`. Nothing else happens: the robot does not move, the bridge logs nothing, no error appears
anywhere. MQTT does not know who should be listening; a message to an address nobody subscribes to just disappears.

**Restore:** Ctrl-C in T4, start the normal T4 line.

**Lines that explain it:** `ros2_ws/src/amr_vda5050/amr_vda5050/config.py` 127 `template = f"uagv/v3/<manufacturer>/<serial>/{kind}"`
and 130 `topics[kind] = resolve_topic(template, manufacturer, serial_number)`; the words come from
`projects/poc-shared/contracts/decisions.yaml` 117-118. `mqtt_link.py` 68-69: the bridge subscribes only to its own
`order` and `instantActions`. Lesson: dashboard and robot agree only because both read one file.

---

## Lab 6.2 An order with a node action (pick)

**Break (T7):** `bridge_run "$ROS && python3 -c \"\$SEND\" lab-2 with-action"` with the normal bridge running.

**What you will see (checked on the bridge core in plain Python, 2026-11-29):** the robot does not move. The next
`state` on T6 carries

```json
{"errorType": "orderError", "errorLevel": "WARNING", "errorDescription": "node and edge actions are not supported by this bridge yet",
 "errorReferences": [{"referenceKey": "orderId", "referenceValue": "lab-2"}, {"referenceKey": "orderUpdateId", "referenceValue": "0"}]}
```

(`errorReferences` added 2026-11-29, Q27: order.schema says a rejected update's orderUpdateId "shall be passed in the
rejection message".)

and `nodeStates` stays empty. The bridge log shows `rejected: node and edge actions are not supported by this bridge yet`.

**Restore:** nothing to undo; send `lab-1` again (a new orderId is accepted, and line 278 clears the old order error).

**Lines that explain it:** `ros2_ws/src/amr_vda5050/amr_vda5050/bridge.py` 121-123:

```python
            if any(node.actions for node in released_nodes) or any(edge.actions for edge in released_edges):
                self._reject_locked("orderError", "node and edge actions are not supported by this bridge yet", refs)
                return
```

and 329-333 `_reject_locked`: log, replace any older error of the same type, publish `state` at once.
Lesson: a refusal must be visible to the fleet manager, so it goes into `state.errors`, not only the robot's log.

---

## Lab 6.3 Pause in the middle of a drive, then resume (the order must survive)

**Break:** send `lab-1`, and while the robot drives to the CNC pad send a `startPause` instant action (T7). Then
send `stopPause`. Then try the old mistake: send `stopPause` first, with no pause before it.

```bash
export STOP='import json, sys, paho.mqtt.publish as pub
from amr_vda5050.config import load_bridge_config
c = load_bridge_config()
kind, action_id = sys.argv[1], sys.argv[2]
m = {"headerId": 1, "timestamp": "2026-11-29T00:00:00.000Z", "version": "3.0.0", "manufacturer": c.manufacturer,
     "serialNumber": c.serial_number, "actions": [{"actionId": action_id, "actionType": kind, "blockingType": "NONE"}]}
pub.single(c.topics["instantActions"], json.dumps(m), qos=1, hostname=c.broker_host, port=c.broker_port)'
bridge_run "$ROS && python3 -c \"\$STOP\" startPause pause-1"
bridge_run "$ROS && python3 -c \"\$STOP\" stopPause resume-1"
```

**What you will see (bridge side checked in plain Python by `tests/test_vda5050_schema.py` in `projects/poc-shared`,
2026-11-29; not run on the robot):** after `startPause` the robot stops (Nav2's goal is cancelled), `state` shows
`"paused": true`, `"driving": false`, `pause-1 FINISHED` in `instantActionStates`, and **both stations still in
`nodeStates`**. After `stopPause`, `"paused": false`, `"driving": true`, and the robot drives on to the **same** CNC
pad, then finishes the order. A `stopPause` with no pause before it is answered FINISHED and changes nothing.
An order sent while paused is accepted but waits until `stopPause`.

Why: VDA 5050 3.0.0 section 6.2.3 (read 2026-11-29 from https://raw.githubusercontent.com/VDA5050/VDA5050/3.0.0/VDA5050_EN.md):
`startPause` "Activates the pause mode" and `stopPause` "Deactivates the pause mode. Movement and all other actions
will be resumed (if any)"; the state's `paused` field is, in the official state.schema, "True: mobile robot is
currently in a paused state ... The mobile robot can resume the order." Until 2026-11-29 (Q26) this bridge had the
two backwards: it stopped the robot on `stopPause`, answered `startPause` FAILED, never set `paused`, and left the
station marked as sent, so the order froze for good.

**Break it for real (code lab, no robot needed):** in `bridge.py` delete the line `self._goal_sent = False` inside
`_start_pause_locked`, then run `cd ../poc-shared && python3 -m pytest tests/test_vda5050_schema.py -q -k pause`.
`test_stop_pause_resumes_the_same_station` fails: after the resume nothing is handed out, which is exactly the frozen
order of the old bug. Put the line back (`git checkout -- ros2_ws/src/amr_vda5050/amr_vda5050/bridge.py`).

**Restore:** nothing to undo after the resume; send a `cancelOrder` (the same STOP line with `cancelOrder` and
another actionId) if you stopped half way.

**Lines that explain it:** `ros2_ws/src/amr_vda5050/amr_vda5050/bridge.py` 33-37 (the supported actions and
the standard's words), 138-143 (startPause and stopPause routed), 175-181 (`take_next_goal` hands out nothing while
`paused`), 294-301 `_start_pause_locked` (paused, driving false, pause flag, station marked unsent), 303-308
`_stop_pause_locked` (resume). `messages.py` 356 and 377 (`paused` in the state). `ros_node.py` 93-97: the ROS side
reads the pause flag before the goal result, cancels the Nav2 goal and forgets the node; the bridge already holds
the station, so the next pass sends it again.

---

## Lab 6.4 The bridge looks for the broker inside its own container

**Break (T4):** start the bridge with `MQTT_HOST` emptied, so the file's `127.0.0.1` is used:

```bash
bridge_run "$ROS && ros2 run amr_vda5050 vda_bridge" -e MQTT_HOST=
```

**What you will see (expected):** the bridge prints `amr_vda5050 ... starting` and then nothing. No `connection`
message on T6 (the dashboard would show `robot_connection` null). Orders sent with T7 are lost. paho keeps retrying
in the background without printing anything (`mqtt_link.py` 2-4: "The connection is asynchronous and retries by
itself"), so the only sign is silence.

**Restore:** Ctrl-C, start the normal T4 line (compose sets `MQTT_HOST=broker`).

**Lines that explain it:** `config.py` 91 (an empty variable counts as not set, so the file's host wins),
`projects/poc-shared/contracts/mqtt_topics.json` `"host": "127.0.0.1"`, `projects/poc-shared/docker-compose.yml` 24
`- MQTT_HOST=broker`. `mqtt_link.py` 41-42: `connect_async` then `loop_start`, so a failed connection never raises.
`tools/demo.sh` 105-108 refuses to start if compose ever loses the `MQTT_HOST=broker` line.

## Sources

VDA 5050 3.0.0 JSON schemas saved in `projects/poc-shared/tests/data/vda5050-3.0.0/` (official, from the VDA 5050
GitHub repository). paho-mqtt 2.x `publish.single` and `connect_async`: paho docs (eclipse.dev/paho, client and
publish helper pages), second-hand from memory of the docs; check against the installed version after the rebuild.
