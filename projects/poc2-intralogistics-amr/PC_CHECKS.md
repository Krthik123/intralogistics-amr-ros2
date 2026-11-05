# PC checks for POC2

Commands that need the PC (Docker daemon, Gazebo, colcon on ROS Jazzy). Run them from the repo root unless a line says otherwise. Append a new heading for each card; do not edit earlier entries.

## B4

Card B4 (Docker image, compose stack, warehouse world, sim launch). Checks run in the cloud sandbox are recorded in the card's commit message and the final report, not here.

1. Validate the shared compose file (no daemon needed):
   ```bash
   docker compose -f projects/poc-shared/docker-compose.yml config -q
   ```
2. Check the warehouse world and robot model with Gazebo Harmonic (needs `gz`, installed with `gz-harmonic`):
   ```bash
   gz sdf -k projects/poc2-intralogistics-amr/ros2_ws/src/amr_bringup/worlds/warehouse.sdf
   gz sdf -k projects/poc2-intralogistics-amr/ros2_ws/src/amr_bringup/models/amr/model.sdf
   ```
   Expected: each prints `Valid` (or the parser's error with the line number).
3. Build the image (needs the Docker daemon; 20 to 30 minutes the first time; check disk first with `df -h`, at least 15 GB free):
   ```bash
   docker compose -f projects/poc-shared/docker-compose.yml build amr
   ```
   Same thing with plain Docker: `docker build -t robo-poc2-amr:jazzy projects/poc2-intralogistics-amr/docker`
   Expected: the build ends with `naming to docker.io/library/robo-poc2-amr:jazzy`. A package-name error shows as `Unable to locate package <name>`: note it, do not guess a fix.
4. Static checks (no Docker):
   ```bash
   make -C projects/poc2-intralogistics-amr check
   ```
5. Build the ROS workspace inside the image:
   ```bash
   make -C projects/poc2-intralogistics-amr build-ws
   ```
6. Gate for block P2-1 (opens a Gazebo window; needs the desktop session):
   ```bash
   make -C projects/poc2-intralogistics-amr sim
   ```
   In a second terminal, while sim runs. Attach to the running sim container (a new `run` container may not discover its topics):
   ```bash
   SIM=$(docker ps -q --filter ancestor=robo-poc2-amr:jazzy | head -1)
   docker exec -it "$SIM" bash -c "source /opt/ros/jazzy/setup.bash && timeout 10 ros2 topic hz /scan; timeout 5 ros2 topic echo --once /scan | grep frame_id"
   docker exec -it "$SIM" bash -c "gz topic -l | grep -E 'scan|imu|odom|cmd_vel'"
   ```
   Expected: `/scan` at about 10 Hz; `frame_id` is `laser`; the Gazebo topic list shows the `/scan`, `/imu`, `/odom` and `/cmd_vel` names. If the frame is not `laser` or the Gazebo names differ, tell the Tutor: the bridge arguments in `sim.launch.py` must be changed to match.
   Then close the X11 access: `make -C projects/poc2-intralogistics-amr xhost-off`
7. Drive test: send a velocity command from the sim container and read the odometry (run after step 6, with `SIM` set as above):
   ```bash
   docker exec -it "$SIM" bash -c "source /opt/ros/jazzy/setup.bash && (timeout 4 ros2 topic pub -r 10 /cmd_vel geometry_msgs/msg/Twist '{linear: {x: 0.2}}' >/dev/null &) ; sleep 1; timeout 3 ros2 topic echo --once /odom | grep -A3 'position:'"
   ```
   Expected: the robot moves in Gazebo and the `x` position in `/odom` is larger than in an earlier read (run it twice to compare).
