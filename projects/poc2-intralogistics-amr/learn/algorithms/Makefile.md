# Algorithm card: Makefile

## 1. Purpose

Give one short command for each POC2 task (build the image, check the files, build the ROS workspace, run the simulator, mapping, localization, tests, the factory quote). The ROS commands run inside the Docker container, so for them the PC needs only Docker and an X11 display. `make quote` and the dashboard in `make demo` run on the PC's own Python (PyYAML for the quote; FastAPI, uvicorn and paho-mqtt for the dashboard).

## 2. Inputs and outputs

- Input: the make target name, for example `make sim`.
- Input: the compose file `projects/poc-shared/docker-compose.yml` and the ROS workspace `ros2_ws/`.
- Output: a container run with the command in the target; the build output folders `ros2_ws/build`, `install` and `log`; the X11 access list changed by `xhost`.
- Units: none.

## 3. Algorithm

1. `make check` runs four static checks without Docker: the sim-file checker, the stack-file checker, a Python compile of the three launch files, and `xmllint` on the two SDF files. Each one exits non-zero on the first problem it finds. `tools/check_sim_files.py:main`
2. `make build-ws` starts a container and runs `colcon build --symlink-install` in `/ros2_ws`. A symlink install points the install folder at the source files, so editing a Python launch file needs no rebuild. `tools/check_sim_files.py:main`
3. `make sim` first opens the X11 display to the container (`xhost +local:docker`), then builds the workspace, then runs `ros2 launch amr_bringup sim.launch.py` in the container. Gazebo draws to the host screen through the mounted X11 socket. `tools/check_sim_files.py:main`
4. `make slam` and `make localize` do the same with `slam.launch.py` and `localize.launch.py`. They assume the workspace was built, which `make sim` does. `tools/check_sim_files.py:main`
5. `make test` builds the one package and runs `colcon test`; `colcon test-result --verbose` prints each result and sets the exit code. `tools/check_sim_files.py:main`
6. `make quote` runs plain Python, no Docker: the factory quote tool writes `quote/factory-quote.md` (robots, chargers, rupees). `tools/factory_quote.py:main`
7. Every ROS target (`build-ws`, `sim`, `slam`, `localize`, `test`) first runs `make ids`, which refuses a `ROS_DOMAIN_ID` outside 0-101 or a `GZ_PARTITION` with characters other than letters, digits, `-` and `_`. Then it starts the container with `-e ROS_DOMAIN_ID=... -e GZ_PARTITION=...` (the `RUN` variable). ROS 2 nodes only find nodes with the same domain ID, and Gazebo nodes only see the same partition, so two runs with different values cannot cross-talk. `tests/test_demo_scripts.py:test_make_n_old_targets_carry_the_shared_default`
8. `make demo`, `make demo-dry-run` and `make demo-video` call `tools/demo.sh` and `tools/record_demo_video.sh` with `ROS_DOMAIN_ID` (default 42) and `GZ_PARTITION` (default poc2-demo) in front, so `make -n demo` shows the IDs. Override on the command line: `make demo ROS_DOMAIN_ID=43 GZ_PARTITION=poc2-b`. One demo at a time: demos share the MQTT topics. Written 2026-11-29, not run. `tests/test_demo_scripts.py:test_make_n_demo_passes_the_ids`

## 4. Parameters and decisions

- The ROS setup line `/opt/ros/jazzy/setup.bash`: fixed by the Jazzy image.
- The compose file path: fixed relative to this Makefile.
- No decision value lives here; the EKF sensor choice is read by the launch file.
- `ROS_DOMAIN_ID ?= 42`, `GZ_PARTITION ?= poc2-demo`: ONE shared default for every ROS target and the demo (night round 3, job 7, 2026-11-29). Shared on purpose: `make sim` in one terminal and `make localize` or `make slam` in another must talk to each other. A run with other values, or a plain `ros2`/Gazebo run with nothing set (domain 0), is kept apart. ROS 2 docs: "ROS 2 nodes on the same domain can freely discover and send messages to each other, while ROS 2 nodes on different domains cannot." (https://github.com/ros2/ros2_documentation/blob/jazzy/source/Concepts/Intermediate/About-Domain-ID.rst). Gazebo Transport docs: GZ_PARTITION "Specifies a partition name for all the nodes declared inside this process." (https://gazebosim.org/api/transport/13/envvars.html)
- Because the default is shared, `make demo` refuses to start while a `make sim` (any amr container) runs.

## 5. What breaks

- No X server on the host: `xhost` fails and the GUI never opens. Gazebo still runs headless when `headless:=true` is passed to the launch file.
- `make sim` before the image exists: compose tries to pull or fails with "no such image". Run `make build` first.
- A step runs in the wrong folder: the `cd /ros2_ws` at the start of each command prevents this.
- `make clean` removes build output only; it does not touch the source.
- `make sim` in one terminal and `make localize ROS_DOMAIN_ID=43` in another: localization never sees the scan or odometry, and nothing prints an error. Use the same values in every terminal.
- A simulator started outside make (or by an older checkout without these variables) runs on domain 0: make targets cannot see it, and it cannot see them.
- Forgetting `make xhost-off`: the container keeps permission to draw on the host screen until reboot or the next `xhost -local:docker`.

## 6. Diagram

```mermaid
flowchart LR
    A[make check] --> B[static checks, no Docker]
    C[make build] --> D[image]
    D --> E[make build-ws colcon]
    V[make ids: check ROS_DOMAIN_ID, GZ_PARTITION] --> E
    E -->|same IDs| F[make sim]
    E -->|same IDs| G[make slam]
    E -->|same IDs| H[make localize]
    E -->|same IDs| I[make test]
    Q[make quote] --> R[quote page, no Docker]
    X[make demo] -->|ROS_DOMAIN_ID, GZ_PARTITION| Y[tools/demo.sh]
```
