# Algorithm card: projects/poc-shared/docker-compose.yml

## 1. Purpose

Start the shared stack with one command: the MQTT broker that the two POCs and the dashboard talk through, the POC2 robot container, and a dashboard placeholder that card B6 replaces. The file describes which containers run, what they can reach, and which ports the PC exposes.

## 2. Inputs and outputs

- Input: the Mosquitto config `mosquitto/mosquitto.conf`; the POC2 Dockerfile (build context `../poc2-intralogistics-amr/docker`); the workspace folder `ros2_ws/`; the decisions folder `contracts/`.
- Output: three services on one private network: `broker` (port 1883), `amr` (no published port; GUI through X11), `dashboard` (port 8000). Only `127.0.0.1` on the PC is published for the broker and the dashboard.
- Units: ports are TCP port numbers; the MQTT broker speaks MQTT 3.1.1 and 5.0.

## 3. Algorithm

1. Name the project `robo-poc`, so container names start with it. `tools/check_stack_files.py:check_compose` (checks the three service names exist)
2. Define the broker from the official Mosquitto 2 image, mount the config read-only, and publish port 1883 on loopback only. A publish on `127.0.0.1` is reachable from this PC and no other device on the network. `tools/check_stack_files.py:check_compose` (checks every published port starts with `127.0.0.1:`)
3. Define the `amr` service from the Dockerfile. It mounts the X11 socket so Gazebo can open a window on the desktop, and `/dev/dri` so Gazebo uses the AMD graphics driver, and sets `MQTT_HOST=broker` so names resolve on the compose network. `tools/check_stack_files.py:check_compose`
4. Define the dashboard as a placeholder that prints a message and sleeps, so the port and name exist before card B6 writes the real app. `tools/check_stack_files.py:check_compose`
5. Start order: `depends_on` makes `amr` and `dashboard` start after `broker` is created. It does not wait for the broker to accept connections; a client must retry. `tools/check_stack_files.py:check_compose`

## 4. Parameters and decisions

- Image tags `eclipse-mosquitto:2`, `python:3.12-slim`: coder choice; Mosquitto 2 is from the plan (I2).
- Ports 1883 and 8000: fixed by the plan's architecture.
- `POC_DECISIONS=/contracts/decisions.yaml`: the path inside the container where decisions reach the robot launch.
- No Karthik decision lives here.

## 5. What breaks

- A port published on `0.0.0.0` (or left out of the `127.0.0.1` prefix): the broker is open to the network with anonymous access on.
- A `./contracts` mount missing: `localize.launch.py` cannot read decisions and stops at start-up.
- `DISPLAY` not set on the host: Gazebo has no window; `make sim` fails at the X11 step.
- Port 1883 already used on the PC: the broker container does not start with "address already in use".
- No `/dev/dri` on the host (for example a cloud sandbox): compose still validates, but `docker compose up` fails on the device line.

## 6. Diagram

```mermaid
flowchart LR
    A[PC loopback 127.0.0.1] --> B[broker :1883]
    A --> C[dashboard :8000]
    B --- D[amr robot container]
    B --- C
    E[mosquitto.conf] --> B
    F[contracts folder] --> D
    G[X11 socket and /dev/dri] --> D
```
