# POC2 - Intra-logistics AMR

A simulated autonomous mobile robot (AMR, a warehouse robot that drives itself) picks up a tote at station A, drops it at station B and docks on its charger. A fleet message in the VDA 5050 standard (the German automotive-industry standard for talking to mobile robots, version 3.0.0) starts the mission, and the robot reports its state back. It slows and stops for obstacles.

Status: **build in progress (hours 4:30 onward of the 24-hour plan). Nothing in this README has been run on the PC yet unless a line says so.**

## Words used here

- **ROS 2 (Robot Operating System 2)**: open-source robot software framework. Programs are "nodes" that talk over named "topics".
- **Nav2**: the ROS 2 navigation stack. It plans a path (planner) and drives along it (controller).
- **Gazebo Harmonic**: an open-source robot simulator with physics and sensors.
- **AMCL and EKF**: AMCL is a particle filter that estimates where the robot is on a saved map. The EKF (extended Kalman filter) mixes wheel odometry and the IMU (inertial sensor) into a smooth position.
- **Collision Monitor**: a Nav2 layer that sits between the controller and the wheels and slows or stops the robot when an obstacle is close. It is a software layer, not a certified safety function.
- **VDA 5050**: the fleet-control message standard. Orders, states and instant actions travel as JSON over MQTT (a small message broker protocol).

## What is in this folder

| Path | What it is |
|---|---|
| `docker/` | The Dockerfile for the ROS 2 Jazzy image (Gazebo, Nav2, SLAM, EKF) |
| `ros2_ws/src/` | The ROS 2 packages: bringup (launch and config), mission, VDA 5050 bridge, launch tests |
| `data/` | A recorded real lidar log, downloaded at run time, never committed |
| `learn/` | Study material: `learn/algorithms/` holds one algorithm card per file |
| `Makefile` | Short commands: `make build`, `make check`, `make build-ws`, `make sim`, `make slam`, `make localize`, `make test`, `make xhost-off`, `make clean` |
| `LEARNING.md` | Where to start reading and in which order |

## Install

You need Docker with the Compose plugin, and a desktop session for the windows (Gazebo and RViz run on this PC's Intel graphics). ROS 2 is not installed on the PC; it runs only inside the container.

```bash
cd projects/poc2-intralogistics-amr
make build            # builds the Docker image from docker/Dockerfile
```

## Run

```bash
xhost +local:docker   # lets the container open windows on your desktop
make sim              # the AMR in the warehouse world, with Gazebo; runs xhost +local:docker itself
make xhost-off        # undo the X11 access when you are done (make sim does not undo it)
```

Check: `ros2 topic hz /scan` (in a second terminal, inside the container) shows a steady rate, and the robot is visible in Gazebo.

## Test

```bash
make test             # colcon build + colcon test for amr_bringup only, headless, inside the image
```

`colcon` is the ROS 2 build tool. `make test` runs it inside the same Jazzy image that CI uses. CI (`.github/workflows/poc.yml`, job `poc2`) builds and tests every package with the `ros-tooling/action-ros-ci` action on every push to the build branch or a `cloud/` branch.

The mission and navigation tests are in `ros2_ws/src/amr_mission` and `ros2_ws/src/amr_tests`. `make test` does not run them yet. To run them in the container:

```bash
docker compose -f ../poc-shared/docker-compose.yml run --rm -e ROS_DOMAIN_ID=42 -e GZ_PARTITION=poc2-demo amr bash -c "cd /ros2_ws && source /opt/ros/jazzy/setup.bash && colcon build --symlink-install && colcon test --packages-select amr_mission amr_tests && colcon test-result --verbose"
```

The targets the tests aim at (10 of 10 goals reached, robot stops inside 0.5 m of an obstacle, 5 unattended mission loops) are the PC gates in `PC_CHECKS.md`, not results yet.

## What is not real yet

- **The robot and the warehouse are simulated.** The robot is a simple AMR model written for this POC (`ros2_ws/src/amr_bringup/models/amr/model.sdf`: body, wheels, caster, lidar, IMU). The warehouse is a 16 m by 10 m hall with shelves, two stations and a charging dock (`worlds/warehouse.sdf`). No real warehouse, robot or charger was used.
- **Safety is a software demo.** The slow and stop zones (1.5 m and 0.5 m) are our chosen numbers, shown in simulation. The Collision Monitor is not a certified safety function. Nothing here is compliant with ISO 3691-4 or any other safety standard, and it must not be used near people.
- **The real lidar log is a stand-in.** The mapping check uses a public recorded laser log (the Intel Research Lab log, from the Radish collection) to test the same code on real sensor noise. It is downloaded at run time and not committed. If the OpenLORIS-Scene data is used for a private replay, it is never shown in the public video, because its licence is not stated.
- **Docking accuracy is measured, not guaranteed.** The docking error is printed after each run; the number is for this simulation only.
- **The fleet side is our own thin bridge.** It speaks the VDA 5050 3.0.0 message format and is checked against the official JSON schemas. It is not a full fleet manager, and no real fleet system has been connected.
- **The mission logic is a simple sequence with retries** written in Python, not a full behaviour-tree system. The retry rule is a choice Karthik makes in block P2-4.
- **The Dockerfile's package names are unverified until the image builds.** The first `make build` on the PC is the real test of them.
