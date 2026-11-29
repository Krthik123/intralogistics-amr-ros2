# Step 6 break-it labs: the VDA 5050 fleet order

**Written 2026-11-29 by night Flow 2 (Q15). NOT RUN live.** These labs need the image rebuilt with
paho-mqtt 2.x from pip (`pip install paho-mqtt==2.2.0`; the apt package `python3-paho-mqtt` is 1.6.1 and too old, `learn/STEP6-LIVE-CHECKLIST.md` 15-24; step 6, waits for Karthik's yes): today `vda_bridge` fails at import in the container.
The bridge-side results (what is accepted, refused or frozen) were checked by running the bridge core in plain
Python on the PC, no ROS and no broker; what the robot does is predicted from the files.

Words. **Broker** = the MQTT post office (Mosquitto, compose service `broker`). **Topic** = the address a message is
published to; here `uagv/v3/OmniSortLab/amr-01/<kind>`. **Retained** = the broker keeps the last message on a topic
and hands it to every new subscriber. **Instant action** = a VDA 5050 command done at once (`cancelOrder`, `stopPause`).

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
{"errorType": "orderError", "errorLevel": "WARNING", "errorDescription": "node and edge actions are not supported by this bridge yet"}
```

and `nodeStates` stays empty. The bridge log shows `rejected: node and edge actions are not supported by this bridge yet`.

**Restore:** nothing to undo; send `lab-1` again (a new orderId is accepted, and line 253 clears the old order error).

**Lines that explain it:** `ros2_ws/src/amr_vda5050/amr_vda5050/bridge.py` 114-116:

```python
            if any(node.actions for node in released_nodes) or any(edge.actions for edge in released_edges):
                self._reject_locked("orderError", "node and edge actions are not supported by this bridge yet")
                return
```

and 288-292 `_reject_locked`: log, replace any older error of the same type, publish `state` at once.
Lesson: a refusal must be visible to the fleet manager, so it goes into `state.errors`, not only the robot's log.

---

## Lab 6.3 stopPause in the middle of a drive (the order freezes)

**Break:** send `lab-1`, and while the robot drives to the CNC pad send a `stopPause` instant action (T7):

```bash
export STOP='import json, paho.mqtt.publish as pub
from amr_vda5050.config import load_bridge_config
c = load_bridge_config()
m = {"headerId": 1, "timestamp": "2026-11-29T00:00:00.000Z", "version": "3.0.0", "manufacturer": c.manufacturer,
     "serialNumber": c.serial_number, "actions": [{"actionId": "stop-1", "actionType": "stopPause", "blockingType": "NONE"}]}
pub.single(c.topics["instantActions"], json.dumps(m), qos=1, hostname=c.broker_host, port=c.broker_port)'
bridge_run "$ROS && python3 -c \"\$STOP\""
```

Then send a new order: `bridge_run "$ROS && python3 -c \"\$SEND\" lab-3"`.

**What you will see (bridge side checked in plain Python, 2026-11-29):** the robot stops (Nav2's goal is
cancelled). `state` shows `actionStates` with `stop-1 FINISHED`, `"driving": false`, and **both stations still in
`nodeStates`**, with no error. The robot never moves again on its own. The new order `lab-3` is refused:
`orderError: order lab-1 is still running`. Only a `cancelOrder` clears it.

Why: the bridge has the two commands **backwards**. In VDA 5050, `startPause` "Activates the pause mode" and
`stopPause` "Deactivates the pause mode. Movement and all other actions will be resumed (if any)"; the robot reports
`paused: true` after startPause and `paused: false` after stopPause (VDA 5050 3.0.0 section 6.2.3, read 2026-11-29 from https://raw.githubusercontent.com/VDA5050/VDA5050/3.0.0/VDA5050_EN.md; corrected 2026-11-29 after the Q24
CodeRabbit review, the first version of this lab had the meanings reversed). This bridge stops the robot on
`stopPause` (the resume command), answers `startPause` FAILED, and never sets `paused`, so a fleet manager sees a
robot still on its order but standing still. **Not fixed:** the code change waits for Karthik's yes (item 2 of
`learn/MORNING-DECISIONS.md`).

**Restore:** send a `cancelOrder` (the STOP line with `"actionType": "cancelOrder"` and another actionId), then `lab-1`.

**Lines that explain it:** `ros2_ws/src/amr_vda5050/amr_vda5050/bridge.py` 131-133 (stopPause only sets
`_stop_requested`), 150-156 (`take_next_goal` returns nothing while `_goal_sent` is still True), 103-104 (a new
orderId is refused while `_pending` is not empty). `ros_node.py` 90-94: the ROS side cancels the Nav2 goal and
forgets the node, but never tells the bridge the node was not reached.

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
