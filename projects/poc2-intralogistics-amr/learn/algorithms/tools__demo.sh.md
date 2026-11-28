# Algorithm card: tools/demo.sh

## 1. Purpose

Start the whole POC2 demo with one command, `make demo` (ship-plan step 9): the simulator, localization, Nav2, the VDA 5050 bridge and the dashboard. **Written, not run yet** (2026-11-29): only `--dry-run` was checked.

It also fixes the cross-talk risk found that night: two simulators started with nothing set join the same ROS 2 network and the same Gazebo world. Every command here gets its own `ROS_DOMAIN_ID` and `GZ_PARTITION`. These separate ROS and Gazebo only: all demos share one MQTT broker and the same VDA 5050 topics, so only one demo runs at a time.

Words: **ROS_DOMAIN_ID** = a number (0 to 101) that splits ROS 2 into separate networks; the ROS 2 docs say nodes "on different domains cannot" discover each other. **GZ_PARTITION** = the same idea for Gazebo's own messages ("Specifies a partition name for all the nodes declared inside this process", Gazebo Transport docs). **Dry run** = print each command instead of running it.

## 2. Inputs and outputs

- Variables (with defaults): `ROS_DOMAIN_ID` 42, `GZ_PARTITION` poc2-demo, `COMPOSE_PROJECT` robo-poc, `HEADLESS` false, `DASHBOARD_PORT` 8000, `SIM_WAIT_S` 20, `NODE_WAIT_S` 10.
- Flags: `--dry-run`, `--help`.
- Output: printed commands (`+ ...`), a running container `poc2-stack-<partition>`, the broker, and the dashboard at `http://127.0.0.1:8000`. Exit 2 for a bad ID, 1 if a precondition fails.

## 3. Algorithm

1. Read the variables; refuse a domain ID outside 0..101 or a partition with spaces or symbols (it also names the container).
2. Real runs only: take one exclusive lock (`$XDG_RUNTIME_DIR/poc2-demo.lock`, or `POC2_DEMO_LOCK`) shared by every partition and held until the script exits, so two demos started at the same moment cannot both pass the checks; then check docker, the image, that no `poc2-stack-*` demo and no other amr container (for example a `make sim`, which since round 3 shares the default IDs 42 / poc2-demo) is already running, that the dashboard port is free, that the image has paho-mqtt, that the PC Python has FastAPI, uvicorn and paho, and that `docker-compose.yml` still sets `MQTT_HOST=broker` for the amr service (the bridge reads it before `mqtt_topics.json`, see `config.py:broker_address`). Any failure stops the demo before anything starts. On 2026-11-29 two of these fail (see "What breaks").
3. Build `ros2_ws` in a throwaway container, with both IDs set.
4. Open the screen to Docker (`xhost +local:docker`) unless headless.
5. Start the MQTT broker only if it is not already running, and remember whether this script started it.
6. Start ONE detached container with both IDs set twice (as container variables and again in the shell): sim, wait 20 s, localization (EKF + AMCL), wait 10 s, Nav2, wait 10 s, then the bridge in the foreground of that container. One container means no ROS traffic between containers.
7. Run the dashboard on the PC in the foreground.
8. On exit (Ctrl-C or error): stop the stack container, stop the broker only if step 5 started it, close the screen access.

The `run` helper prints each command shell-quoted, then runs it unless `--dry-run`.

## 4. Parameters and decisions

- Defaults 42 / poc2-demo are coder choices, and since round 3 they are the Makefile's one shared default for every ROS target: anything but domain 0 and the default partition keeps the demo off a plain `ros2` or Gazebo run, and the preflight keeps it off a running `make sim`. Other values are set like this: `make demo ROS_DOMAIN_ID=43 GZ_PARTITION=poc2-b`. A second demo at the same time is refused: it would need its own MQTT topics or broker port (not built).
- The waits (20 s, 10 s) are guesses; a launch file that waits for `/scan` would be better (not built).
- Since round 3 (2026-11-29) `make sim`, `slam`, `localize`, `test` and `build-ws` pass the same two IDs.

## 5. What breaks

- Today (2026-11-29) the preflight stops a real run for two reasons: the image lacks `python3-paho-mqtt`, and the PC Python lacks FastAPI and paho. The third blocker (broker host 127.0.0.1 inside the container) was fixed in round 3: `MQTT_HOST=broker` from compose now wins over the file.
- Someone removes `MQTT_HOST=broker` from compose: the preflight stops the demo, because the bridge would look for the broker inside its own container.
- A launch fails (for example Nav2 crashes): the chain keeps going, because each launch is started in the background. Watch `docker logs poc2-stack-<partition>`.
- A demo still holding the lock (or one that hung): the next one says "another demo is starting or running"; the lock frees itself when that script exits.
- Port 8000 already answering: the preflight refuses. Port 1883 taken by a broker outside compose: the broker step fails; the compose file fixes that port.
- Two demos would share the broker, so the cleanup's "stop the broker if I started it" would be unsafe; the one-demo rule avoids that.
- Killed with `kill -9`: no cleanup; stop the container by hand with `docker stop poc2-stack-<partition>`.

## 6. Diagram

```mermaid
flowchart LR
    V["ROS_DOMAIN_ID, GZ_PARTITION"] --> P{"preflight ok?"}
    P -->|no| X["stop, print why"]
    P -->|yes| B["colcon build"]
    B --> K["broker, if not up"]
    K --> S["stack container"]
    S --> S1["sim"] --> S2["EKF + AMCL"] --> S3["Nav2"] --> S4["vda_bridge"]
    K --> D["dashboard :8000"]
    D -->|Ctrl-C| C["cleanup"]
```
