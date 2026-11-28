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
7. `make demo`, `make demo-dry-run` and `make demo-video` call `tools/demo.sh` and `tools/record_demo_video.sh` with `ROS_DOMAIN_ID` (default 42) and `GZ_PARTITION` (default poc2-demo) in front, so `make -n demo` shows the IDs. Override on the command line: `make demo ROS_DOMAIN_ID=43 GZ_PARTITION=poc2-b`. One demo at a time: demos share the MQTT topics. Written 2026-11-29, not run. `tests/test_demo_scripts.py:test_make_n_demo_passes_the_ids`

## 4. Parameters and decisions

- The ROS setup line `/opt/ros/jazzy/setup.bash`: fixed by the Jazzy image.
- The compose file path: fixed relative to this Makefile.
- No decision value lives here; the EKF sensor choice is read by the launch file.
- `ROS_DOMAIN_ID ?= 42`, `GZ_PARTITION ?= poc2-demo`: used only by the demo targets. The older targets (`sim`, `slam`, `localize`, `test`) set neither, so two of them at once share one ROS network and one Gazebo world.

## 5. What breaks

- No X server on the host: `xhost` fails and the GUI never opens. Gazebo still runs headless when `headless:=true` is passed to the launch file.
- `make sim` before the image exists: compose tries to pull or fails with "no such image". Run `make build` first.
- A step runs in the wrong folder: the `cd /ros2_ws` at the start of each command prevents this.
- `make clean` removes build output only; it does not touch the source.
- Forgetting `make xhost-off`: the container keeps permission to draw on the host screen until reboot or the next `xhost -local:docker`.

## 6. Diagram

```mermaid
flowchart LR
    A[make check] --> B[static checks, no Docker]
    C[make build] --> D[image]
    D --> E[make build-ws colcon]
    E --> F[make sim]
    E --> G[make slam]
    E --> H[make localize]
    E --> I[make test]
    Q[make quote] --> R[quote page, no Docker]
    X[make demo] -->|ROS_DOMAIN_ID, GZ_PARTITION| Y[tools/demo.sh]
```
