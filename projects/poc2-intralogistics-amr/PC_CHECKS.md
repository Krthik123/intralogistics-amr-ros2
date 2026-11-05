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
Append-only log of checks that need the PC (Docker, Gazebo, ROS 2 Jazzy). Each card adds its own heading.

## B11

Card B11 (Nav2 parameters, Collision Monitor, keepout and speed masks, launch and launch tests). Run these on the PC, in this order. Paths follow the compose file from card B4.

1. Checks that run anywhere (no ROS needed). From the repository root:
   ```bash
   python3 -m pytest projects/poc2-intralogistics-amr/ros2_ws/src/amr_tests/test_nav_config.py -q
   python3 projects/poc-shared/tools/check_learning_coverage.py
   ```
   Expected: `10 passed` and `learning coverage OK`.

2. Regenerate the masks after any change to decisions.yaml (no ROS needed):
   ```bash
   python3 projects/poc2-intralogistics-amr/ros2_ws/src/amr_bringup/maps/make_filter_masks.py
   ```
   Expected: `wrote keepout_mask and speed_mask: 400 x 400 px at 0.05 m, speed zone limit 30 percent`.

3. Build the two packages inside the POC2 container (ROS 2 Jazzy):
   ```bash
   docker compose -f projects/poc-shared/docker-compose.yml run --rm amr \
     bash -lc "cd /ws && colcon build --packages-select amr_bringup amr_tests --symlink-install"
   ```
   Needs `amr_bringup/package.xml` and its CMakeLists.txt from card B4 (not in B11's card). Without them, colcon cannot find amr_bringup.

4. Start the simulator, then the navigation stack (two terminals, inside the container):
   ```bash
   ros2 launch nav2_bringup tb4_simulation_launch.py headless:=True
   ros2 launch amr_bringup nav.launch.py use_sim_time:=true
   ```
   Gate: no node reports `failed` and every lifecycle manager reports the nodes active. Then check the parameters the plan depends on:
   ```bash
   ros2 param get /planner_server GridBased.plugin          # nav2_smac_planner::SmacPlanner2D
   ros2 param get /controller_server FollowPath.plugin      # nav2_mppi_controller::MPPIController
   ros2 param get /collision_monitor PolygonSlow.points     # 1.7 m reach for the default 1.5 m slow zone
   ```

5. Launch tests (the gate for P2-3, 10/10 goals and the stop). Stop the step-4 launch first; the test starts its own navigation stack:
   ```bash
   colcon test --packages-select amr_tests
   colcon test-result --verbose
   ```
   Expected: `test_spawn_scan_and_odometry`, `test_localize_map_to_base_link`, `test_reach_ten_goals` and `test_stop_for_obstacle` all pass. Before the gate, replace the placeholder `GOALS` in `amr_tests/test_navigation.py` with free aisle cells of the depot map, and `test_localize` needs AMCL or SLAM from P2-2 running.

6. Record the speeds for the P2-3 gate (logged, not asserted by the test): in a third terminal,
   ```bash
   ros2 topic echo /cmd_vel --field linear.x
   ```
   Expected: values near 0.12 m/s inside the slow zone and 0.0 inside the stop zone.

### Not verified in the cloud (fix on the PC if any fails)

- Nav2 Jazzy key names for Collision Monitor (`polygons`, `action_type`, `slowdown_ratio`, `observation_sources`), taken from search summaries, not the official page (docs.nav.ros.org is blocked from the cloud sandbox).
- Keepout and speed filter wiring: the speed mask in `raw` mode with background 100 and the speed topic `speed_limit`.
- MPPI keys `vy_max`, `ay_max`, `az_max`, and the critic names.
- Launch-level details: that `launch_ros` accepts the merged parameter file for every node, and the map server node names.
- The `front_wedge` zone shape has only the sandbox geometry test; the Collision Monitor has not run it.
