# Step 9 break-it labs: one start command and the demo video

**Written 2026-11-29 by night Flow 2 (Q15).** Labs 9.1 to 9.3 stop before anything starts, so they **were run on the
PC** (2026-11-29) and their output below is real. Labs 9.4 and 9.5 start Docker and the simulator and were **NOT RUN**;
they also need the image rebuilt with `python3-paho-mqtt` (step 6), because `make demo` refuses to start without it.

Words. **Preflight** = the checks `tools/demo.sh` runs before it starts anything. **Lock** = a file only one program
can hold at a time (`flock`); the demo holds it for its whole run. **Dry run** = print every command, start nothing.

## Set up (every lab)

Run from `projects/poc2-intralogistics-amr/`.

```bash
export ROS_DOMAIN_ID=42 GZ_PARTITION=poc2-demo
LAB=$(mktemp -d)          # scratch files; nothing is ever deleted by these labs
```

---

## Lab 9.1 Bad isolation values (run)

**Break:**

```bash
ROS_DOMAIN_ID=150 GZ_PARTITION=$GZ_PARTITION bash tools/demo.sh --dry-run; echo "exit $?"
ROS_DOMAIN_ID=$ROS_DOMAIN_ID GZ_PARTITION='bad/name' bash tools/demo.sh --dry-run; echo "exit $?"
```

**What you will see (run 2026-11-29):**

```
ROS_DOMAIN_ID must be a whole number from 0 to 101 (ROS 2 docs), got '150'
exit 2
GZ_PARTITION must be letters, digits, '-' or '_' (it is also used in a container name), got 'bad/name'
exit 2
```

Even a dry run refuses: the values are checked before anything is printed.

**Restore:** nothing to undo.

**Lines that explain it:** `tools/demo.sh` 51-58. The domain limit is the ROS 2 docs' "choose a domain ID between 0
and 101, inclusive" (quoted at 13-15); the partition is also part of the container name (36
`STACK_NAME="poc2-stack-${GZ_PARTITION}"`), and Docker names cannot hold `/`. `make demo` does not run the Makefile's
`ids` check, but it calls this script with the same values, so `make demo ROS_DOMAIN_ID=150` refuses here too.

---

## Lab 9.2 A second demo while one is starting (run)

**Break:** hold a scratch copy of the demo lock for 5 seconds and start a real (not dry) demo against it:

```bash
( flock "$LAB/poc2-demo.lock" sleep 5 & ) ; sleep 1
ROS_DOMAIN_ID=$ROS_DOMAIN_ID GZ_PARTITION=$GZ_PARTITION POC2_DEMO_LOCK="$LAB/poc2-demo.lock" bash tools/demo.sh; echo "exit $?"
```

**What you will see (run 2026-11-29):**

```
# POC2 demo: ROS_DOMAIN_ID=42 GZ_PARTITION=poc2-demo compose project=robo-poc headless=false
another demo is starting or running (lock <LAB>/poc2-demo.lock); only one runs at a time
exit 1
```

Nothing was built or started: the lock comes before the preflight and before step 1.

**Restore:** nothing to undo; the `sleep` lets go of the lock after 5 seconds.

**Lines that explain it:** `tools/demo.sh` 62 (one lock file for every demo on the PC, whatever the partition),
131-134:

```bash
  # One lock for every partition, held until this script exits: demos share the MQTT topics, and two runs
  # that pass preflight at the same moment would both start (CodeRabbit, 2026-11-29).
  exec 9>"$DEMO_LOCK"
  flock -n 9 || { echo "another demo is starting or running (lock $DEMO_LOCK); only one runs at a time" >&2; exit 1; }
```

Why the lock covers every partition: `GZ_PARTITION` and `ROS_DOMAIN_ID` separate Gazebo and ROS, but **not MQTT**.
Two demos would share the broker and the `uagv/v3/OmniSortLab/amr-01/...` topics (lines 21-22), so one robot would
take the other's orders.

---

## Lab 9.3 The video sends the factory order (run)

**Break (not really a break, a comparison):**

```bash
ROS_DOMAIN_ID=$ROS_DOMAIN_ID GZ_PARTITION=$GZ_PARTITION bash tools/record_demo_video.sh --dry-run > "$LAB/warehouse.txt"
ROS_DOMAIN_ID=$ROS_DOMAIN_ID GZ_PARTITION=$GZ_PARTITION bash tools/record_demo_video.sh --dry-run --factory > "$LAB/factory.txt"
diff "$LAB/warehouse.txt" "$LAB/factory.txt"
```

**What you will see (run 2026-11-29):** exactly two lines differ, the order note and the `curl` that sends it:

```
< # order from mission.yaml: {"stations": [{"x": 2.0, "y": 0.0, "theta": 0.0}, {"x": -2.0, "y": 1.5, "theta": 3.14159}]}
> # order from mission_factory.yaml: {"stations": [{"x": -5.0, "y": 4.45, "theta": 1.5708}, {"x": -1.0, "y": 3.55, "theta": -1.5708}]}
```

Everything else (the demo's commands, the isolation values, the ffmpeg line) is the same.

**Lines that explain it:** `tools/record_demo_video.sh` 44 (`--factory` swaps the mission file), 58-66 (the order
is built from the file's `pick_up` and `drop_off`, `yaw` becomes `theta`), 11-13 (the sim still loads the warehouse
world, `launch/sim.launch.py` 16, so the factory order drives through a hall that still looks like a warehouse).

---

## Lab 9.4 Demo while `make sim` is running (NOT RUN)

**Break:** in one terminal `make sim` (it uses the same default `ROS_DOMAIN_ID=42 GZ_PARTITION=poc2-demo`); in a
second terminal `make demo`.

**What you will see (expected):**

```
an amr container is already running (<name>), e.g. make sim; with the shared IDs it would join the demo's ROS network, so stop it first
demo not started: fix the lines above
```

**Restore:** Ctrl-C in the `make sim` terminal, then `make xhost-off`.

**Lines that explain it:** `tools/demo.sh` 89-94 (any running container of the compose `amr` service is refused) and
18-20: the Makefile and the demo share one default on purpose, so `make sim` and `make localize` find each other,
which also means a forgotten `make sim` would join the demo's ROS network and publish a second `/scan`.

---

## Lab 9.5 Start localization before the simulator is ready (NOT RUN)

**Break:** `SIM_WAIT_S=1 NODE_WAIT_S=1 make demo` (after the step 6 rebuild).

**What you will see (expected):** the stack still starts, but localization and Nav2 come up before Gazebo publishes
`/scan` and `/clock`. Expect AMCL warnings about missing scans or transforms, and Nav2's lifecycle manager may fail to
activate (`bond` or transform timeouts). The dashboard still answers on port 8000, so the page looks alive while the
robot cannot drive: an order is accepted and then fails with a `navigationError`.

**Restore:** Ctrl-C (the demo's cleanup stops the stack container), then `make demo` with the default waits.

**Lines that explain it:** `tools/demo.sh` 37-38 (`SIM_WAIT_S` 20 s, `NODE_WAIT_S` 10 s) and 73-77: the stack is
started with fixed `sleep`s, not readiness checks. A real readiness check (wait for `/scan`, then for the Nav2
lifecycle nodes to be `active`) is the honest fix; `README-ship-draft.md` proposes a launch test that does exactly that.
