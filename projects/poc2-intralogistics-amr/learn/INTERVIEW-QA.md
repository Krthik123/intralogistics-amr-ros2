# Interview prep: 30 questions about the POC2 robot

Written 2026-11-29. Each answer has three parts: **Say** (the plain-words answer), **In my robot** (where it lives,
file and lines, paths under `ros2_ws/src/` unless they start with `projects/` or `quote/`), and **Honest limit**
where the robot falls short. Questions marked *(asked)* are copied from
`docs/research/offers-2026-11/A-interview-questions.md` in the main repo (company and source named there; that file
says they are self-reported and second-hand). The rest are the follow-ups an interviewer asks about this project.

**What has really run, so never claim more** (`README-ship-draft.md` 43-46, 64): the SLAM map was built on the PC
(gate P2-2: walls and 6 shelves, robot back within 4 cm of its start). Navigation to goals, the obstacle stop,
missions and docking are built and unit-tested but **have not run end to end in the simulator** (gates P2-3, P2-4
open). The VDA 5050 bridge passes the official schema tests and a broker round trip in the cloud, but the Docker
image does not yet have the MQTT library (`README-ship-draft.md` 33).

```
 /scan /odom /imu ─► EKF ─► SLAM or AMCL ─► Nav2 (planner ─► MPPI ─► smoother) ─► Collision Monitor ─► /cmd_vel
                                              ▲ goals                                   stop / slow zones
 fleet manager ─VDA 5050 over MQTT─► bridge ─► mission (pick, drop, dock, retry rule) ──┘
```

## A. Frames and TF (4)

**1. *(asked)* "How do you handle transform trees (tf) and coordinate frames in a mobile robot setup?"**
- Say: every sensor and the robot body get a named frame, and TF stores how each frame sits relative to its
  parent. Rule: each link has exactly one publisher. My tree is `map -> odom -> base_link -> laser / imu_link`.
- In my robot: `amr_bringup/launch/sim.launch.py` 52-53 (the fixed sensor frames, and Gazebo's own TF deliberately
  not bridged so there is only one `odom -> base_link` publisher); 54-71 the two `static_transform_publisher` nodes
  (laser at x 0.1, z 0.2; IMU at z 0.1).
- Honest limit: the offsets are from my own robot model, not a measured real robot.

**2. Why both `map -> odom` and `odom -> base_link`? Why not one link?**
- Say: odom is smooth but drifts; map is correct over time but can jump when localization corrects. Splitting
  them lets the controller use the smooth one and the planner use the correct one.
- In my robot: `amr_bringup/config/ekf.yaml` 11 `publish_tf: true  # publish odom -> base_link`, 13 "AMCL adds
  map -> odom on top"; `amr_bringup/config/slam.yaml` 16-18 slam_toolbox publishes map -> odom while mapping. The
  local costmap works in odom (`amr_bringup/config/nav2_params.yaml` 187), the global one in map (219).

**3. *(asked)* "Walk me through how you handle coordinate transformations (TF trees) across different sensor frames when data arrives asynchronously."**
- Say: every message carries a timestamp; TF keeps a short history, so a node asks "where was the laser at the time
  this scan was taken", not "now". If the transform is too old, the node refuses the data instead of guessing.
- In my robot: `amr_bringup/config/collision_monitor.yaml` 13 `transform_tolerance: 0.2` (seconds of allowed
  transform age) and 14 `source_timeout: 1.0` (an old scan counts as missing); `amr_bringup/config/slam.yaml` 39-40
  `transform_timeout: 0.2`, `tf_buffer_duration: 30.0`.

**4. A real bug you hit with frames?**
- Say: slam_toolbox's stock config expects a `base_footprint` frame. My robot has none, so it logged "Failed to
  compute odom pose" for every scan and built no map. Fix: set `base_frame: base_link`.
- In my robot: `amr_bringup/config/slam.yaml` 1-3 (the comment records the bug) and 18.

## B. SLAM and localization (6)

**5. *(asked)* "How do algorithms like SLAM ... work?"**
- Say: SLAM builds the map and finds the robot on it at the same time. Each new lidar scan is slid over the recent
  ones until walls line up (scan matching), which gives the move. The poses form a graph; when the robot returns to
  a known place, loop closure adds a link and the whole path is straightened.
- In my robot: `amr_bringup/config/slam.yaml` 45 `use_scan_matching: true`, 47-48 a new scan only after 0.5 m or
  0.5 rad, 55 `do_loop_closing: true`, 54 searched within 3 m, 34 `resolution: 0.05` (5 cm cells).
- Result: gate P2-2 passed on the PC, map has walls and 6 shelves, robot back within 4 cm (commit a372151).

**6. *(asked)* "How does AMCL (Adaptive Monte Carlo Localization) work?"**
- Say: on a saved map, AMCL keeps a cloud of guesses (particles) of where the robot is. Each scan is compared to
  what each guess should see; good guesses get weight, bad ones die, and the cloud is resampled. "Adaptive" = it uses
  more particles when unsure, fewer when sure.
- In my robot: `amr_bringup/launch/localize.launch.py` 1 and 60-71: Nav2's own localization bundle (map_server + amcl).
- Honest limit: AMCL runs on Nav2's stock parameters (line 69 points at `nav2_bringup`'s `nav2_params.yaml`); I have
  not tuned it, and it has not yet been run for the P2-3 gate.

**7. *(asked)* "How would you handle a situation where the LiDAR-based SLAM loses tracking in a symmetrical or featureless environment (like a long corridor)?"**
- Say: in a corridor every scan looks the same along its length, so scan matching cannot tell how far you moved.
  Then lean on odometry (EKF of wheels + IMU), slow down, add features (reflectors, landmarks), or use loop closure
  once a distinct place is seen. Detect it by watching the match score / covariance grow.
- In my robot: the EKF prior comes from `amr_bringup/config/ekf.yaml` 17-35; slam_toolbox rejects weak matches
  below `link_match_minimum_response_fine: 0.1` (`slam.yaml` 52) and weak loop closures below 0.45 (59).
- Honest limit: my hall is 16 m x 10 m with shelves, not a long corridor; I have not tested this failure.

**8. Why 5 cm cells? What happens at 1 cm or 20 cm?**
- Say: smaller cells = more detail but more memory and slower planning; bigger = faster but narrow gaps vanish.
  5 cm is the stock value and fine for a 0.4 m wide robot with a 0.55 m inflation.
- In my robot: `slam.yaml` 34; costmaps use the same 0.05 (`nav2_params.yaml` 192, 222).

**9. How do you know the map is good?**
- Say: walls straight and closed, shelves where the world says, and the robot returns to its start pose with small
  error after a loop.
- In my robot: gate P2-2, back within 4 cm; driving script `tools/map_drive.py` (path from project root).

**10. Have you used real sensor data, or only simulation?**
- Say: the plan replays the public Intel Research Lab lidar log (Radish collection) through the same mapping code to
  see real noise. The converter is written and tested.
- In my robot: `tools/radish_to_bag.py`; `PC_CHECKS.md` 252 (9 tests passed in the sandbox, the real log could not
  be fetched there). Honest limit: the download and real replay wait for Karthik's yes (step 8).

## C. State estimation (3)

**11. *(asked)* "How do you filter sensor noise (e.g., using Kalman filters ...)?"**
- Say: an EKF predicts the next pose from the motion model, then corrects it with each sensor, weighting each by how
  much it is trusted (its covariance). It stays linear around the current guess, which is why it is "extended".
- In my robot: `amr_bringup/config/ekf.yaml` 9 `frequency: 30.0`, 10 `two_d_mode: true` (flat floor: ignore z, roll,
  pitch).

**12. Which sensor gives which number to the EKF, and why?**
- Say: wheels give x, y, yaw, forward speed and turn rate; the IMU gives only yaw and turn rate, because IMU
  acceleration integrated twice drifts fast.
- In my robot: `ekf.yaml` 18-22 (wheel row: x, y, yaw, vx, vyaw true), 28-32 (IMU row: yaw, vyaw), 35
  `imu0_relative: true`. Which sensors are fused is a decision, not code: `projects/poc-shared/contracts/decisions.yaml`
  92 `p2_2_ekf_fuses: [wheel_odometry, imu]`; `amr_bringup/launch/localize.launch.py` 37-41 switches the unchosen one off.

**13. *(asked)* "If a robotic system experiences ... sensor drift in a field environment, how would you systematically debug it?"**
- Say: split the chain: raw sensor (is the IMU yaw drifting at rest?), then odometry alone, then the EKF output,
  then localization. Record a bag, replay, compare each stage against a known reference.
- Honest limit, say it before they find it: in my sim the wheel odometry is noise-free (Gazebo's diff-drive plugin
  has no noise tag, `amr_bringup/models/amr/model.sdf` 152-153), and sensor noise values are coder defaults
  (`model.sdf` 4). Real wheel slip would make the EKF matter far more.

## D. Nav2: planning and control (7)

**14. *(asked)* "Explain how path planning algorithms (like A*, Dijkstra, or RRT) work and their trade-offs in dynamic warehouse environments."**
- Say: A* searches grid cells outward from the start, always expanding the cell with the lowest "cost so far +
  guess to goal"; Dijkstra is A* with no guess (slower, same answer); RRT grows random branches, good in high
  dimensions (arms), poor at shortest paths. On a 2D floor grid, A*-style is the right tool.
- In my robot: `amr_bringup/config/nav2_params.yaml` 28 `nav2_smac_planner::SmacPlanner2D` (an A* family planner on
  the costmap), 29 tolerance 0.125 m, 36 max 2 s, 37 `cost_travel_multiplier: 2.0` (keep away from costly cells).

**15. Global planner vs local controller: what is the difference?**
- Say: the planner draws the whole route once per goal on the full map; the controller picks the next wheel command
  20 times a second on a small window, reacting to new obstacles.
- In my robot: planner above; controller `nav2_params.yaml` 66 `nav2_mppi_controller::MPPIController`, 50
  `controller_frequency: 20.0`.

**16. How does MPPI choose a velocity?**
- Say: each cycle it samples about 2,000 random speed sequences, simulates each 56 steps ahead, scores them with
  "critics" (collision, follow path, reach goal, prefer forward), and blends the best ones.
- In my robot: `nav2_params.yaml` 67-69 (56 steps x 0.05 s = 2.8 s ahead, 2,000 samples), 71 `DiffDrive`,
  75-78 limits (0.5 m/s forward, 1.9 rad/s turn), critics 88-137 (e.g. 106-113 CostCritic, 115-123 PathAlignCritic).

**17. *(asked)* "How do mobile robots handle obstacle avoidance and local costmaps dynamically in tight spaces?"**
- Say: the lidar marks occupied cells and clears free ones by ray tracing; inflation spreads cost around obstacles
  so paths keep a margin; the local costmap rolls with the robot.
- In my robot: `nav2_params.yaml` 189-190 rolling 3 m window, 193 `robot_radius: 0.2`, 202-203 clearing and marking,
  211-212 `cost_scaling_factor: 3.0`, `inflation_radius: 0.55`.

**18. What are keepout and speed zones?**
- Say: extra map layers ("masks") drawn by hand: the robot may never plan through a keepout area, and must slow
  inside a speed area.
- In my robot: `nav2_params.yaml` 226 `filters: ["keepout_filter", "speed_filter"]`, 248-256; masks in
  `amr_bringup/maps/keepout_mask.yaml`, `speed_mask.yaml`, made by `maps/make_filter_masks.py`; speed limit 30 %
  (`decisions.yaml` 99, a coder default, not yet Karthik's decision).

**19. What does the robot do when it gets stuck?**
- Say: the progress checker declares "stuck" if the robot moves less than 0.5 m in 10 s; the behaviour tree then tries
  recoveries (spin, back up, wait); if those fail, the goal fails and my mission's retry rule takes over.
- In my robot: `nav2_params.yaml` 57-59, 147 recovery plugins; retry rule in Q24.

**20. What is a lifecycle node and why does Nav2 use them?**
- Say: a node that starts "unconfigured" and is moved through configure -> activate by a manager, so everything
  starts in a known order and can be restarted cleanly.
- In my robot: `nav2_params.yaml` 288-291 `lifecycle_manager_navigation` with the 6 node names in start order.

## E. Safety (4)

**21. *(asked)* "How would you design a validation framework to test the reliability and safety of ... robots before real-world deployment?"**
- Say: make the safety numbers explicit and testable: a stop zone and a slow zone, an independent last check before
  the wheels, and pass/fail gates (10 of 10 goals, stop inside 0.5 m, 5 unattended missions) run in simulation first.
- In my robot: gates in `PC_CHECKS.md` 93 and `README.md` 60; tests in `amr_tests/test_navigation.py`.
- Honest limit: those simulator gates are not yet run (P2-3, P2-4 open).

**22. Explain your Collision Monitor.**
- Say: a separate node between the speed smoother and the wheels. If 4 or more lidar points fall in the stop zone it
  publishes zero; in the slow zone it cuts speed to 40 %. It does not trust the planner.
- In my robot: `amr_bringup/config/collision_monitor.yaml` 10-11 (`cmd_vel_smoothed` in, `cmd_vel` out), 21-22 stop
  with `min_points: 4`, 28 and 32 slowdown 0.4, 37 ignores returns below 0.15 m (floor).

**23. Where do the zone sizes come from, and what are they today?**
- Say: from a decisions file, not from code, so a decision changes the robot without a rebuild. Today: slow at 1.5 m,
  stop at 0.5 m, front rectangle. The zone starts at the robot's axle, so with a 0.25 m front the stop zone reaches
  0.75 m ahead of base_link and the slow zone 1.75 m.
- In my robot: `projects/poc-shared/contracts/decisions.yaml` 95-98; `amr_bringup/launch/zone_geometry.py` 98-99
  refuses `stop >= slow`, 107-113 the rectangle corners, 23-41 robot front read from the robot model (0.25 m), half-width 0.20 m.
- Honest limit: the front used to be a typed 0.20 m while `docking.yaml` used the model's 0.25 m; since the night review
  both come from `models/amr/model.sdf` (one function, tested). Zones are still not measured on a real robot.

**24. Is this a certified safety system? What would it take?**
- Say: no. A software Collision Monitor is not a safety function. A real AMR needs a safety-rated lidar with
  hardware stop zones, a safety PLC, and compliance with ISO 3691-4 (driverless industrial trucks). Also: the docking
  controller in Nav2 publishes `cmd_vel` straight to the robot, bypassing my smoother and Collision Monitor.
- In my robot: `README.md` 65 (not compliant with ISO 3691-4, not for use near people); `amr_bringup/launch/nav_layout.py`
  48-51 (the docking bypass); options and my recommendation in `learn/DECISION-docking-safety.md`.

## F. Mission and docking (2)

**25. *(asked)* (FSM take-home) "Demonstrate recovery behaviors when a simulated pick attempt fails or an E-stop signal is received."**
- Say: my mission is a small state machine: pick_up -> drop_off -> dock. On success go next; on an operator cancel
  stop at once (never retry); on failure retry up to `max_retries`, then either skip the station or abort and report,
  by a rule read from the decisions file. The logic has no ROS in it, so it is tested in plain Python.
- In my robot: `amr_mission/amr_mission/mission_logic.py` 20-22, 125-138; rule `decisions.yaml` 102-104 (2 retries,
  then `abort_and_report`); ROS side `amr_mission/amr_mission/mission.py` 113-135. Tests: 23 passed
  (`night-report-flow2.md` 36).
- Honest limit: Python, not a behaviour tree; not yet run against the simulator.

**26. How does docking work and how accurate is it?**
- Say: Nav2 drives to a staging pose 0.7 m in front of the charger, then the docking server takes the last stretch in
  the smooth odom frame (map can jump) and calls it docked within 0.05 m. My mission measures and logs the final
  error in metres after each dock.
- In my robot: `amr_bringup/config/docking.yaml` 10 `fixed_frame: odom`, 24-29 dock pose arithmetic, 32
  `docking_threshold: 0.05`, 33 staging offset -0.7; `mission.py` 144-148 logs the error.
- Honest limit: not run live yet; no dock detector and no battery in the sim (`docking.yaml` 35, 37).

## G. VDA 5050 and fleets (3)

**27. What is VDA 5050 and why does a factory care?**
- Say: a German standard for how one fleet manager gives jobs to robots from any maker: JSON over MQTT. Orders are
  graphs of nodes (places) and edges (paths), each with a sequence number. A factory cares because it can mix vendors
  under one control system.
- In my robot: `amr_vda5050/amr_vda5050/messages.py` 1-7, 19 `VDA_VERSION = "3.0.0"`, 97-115 order nodes get
  sequenceId 0, 2, 4 and edges 1, 3, 5; schema tests `projects/poc-shared/tests/test_vda5050_schema.py` (42 passed, 2026-11-29).

**28. What happens if the robot loses its connection to the fleet manager?**
- Say: at connect time the robot registers an MQTT "last will": a CONNECTION_BROKEN message the broker publishes for it if it
  disappears without saying goodbye. On connect it publishes ONLINE, retained, so a late listener sees the current state;
  on an orderly stop it publishes OFFLINE itself, because the broker sends no will on a clean disconnect.
- In my robot: `amr_vda5050/amr_vda5050/mqtt_link.py` 36 (`will_set(..., retain=True)`), 20 QoS 1;
  `amr_vda5050/amr_vda5050/bridge.py` `connection_will`, `connection_goodbye`; `mqtt_link.py` `stop`.

**29. How do you handle a bad or conflicting order?**
- Say: never ignore it silently. Bad JSON, a stale `orderUpdateId`, a new order while one runs, or actions I do not
  support are rejected with a named error in the state message. Unsupported instant actions are reported FAILED.
- In my robot: `bridge.py` 83-93 (bad JSON -> `messageError`), 106-112 (update id must increase; one order at a time),
  121-123 (node/edge actions not supported yet), 126-171 (only `cancelOrder`, `startPause`, `stopPause` and
  `clearInstantActions` run; pause and resume follow VDA 5050 3.0.0 section 6.2.3, fixed 2026-11-29); `messages.py`
  185-236 refuses wrong JSON types and messages for another robot (Q27, `learn/VDA5050-CONFORMANCE.md`).
- Honest limit: one robot, not a fleet manager; no traffic control or multi-robot path finding.

## H. Cost (1)

**30. Does this robot make business sense for an Indian factory?**
- Say: at the base case, no. I measured the robot's real average speed on the plant: 0.21 m/s over 86 m, not the
  0.5 m/s limit, because turns, final alignment and safety slow-downs eat the time. At that speed the plant needs
  3 robots and 1 charger: ₹76,50,000, saving ₹50,160 a year after service, so payback is 1,830 months. No scenario
  in the grid gets inside 36 months; the best is 3 shifts, 7 days, above-minimum pay and a 40 % cheaper robot
  (47 months). So the levers are speed (a faster, tuned robot needs fewer units) and a cheaper robot class. Every
  input carries a source, and 33 of 39 are assumed.
- In my robot: `quote/factory-quote.md` 3 (assumed-prices banner), 11-19 (answer), 44-45 (3-shift rows), 71-77 (what it
  says); `tools/factory_quote.py`, `tools/business_case.py`.

## One-minute project pitch (for "tell me about a project")

"I built a simulated factory AMR on ROS 2 Jazzy in Docker on an AMD PC. Wheels and IMU go through an EKF; I mapped
the hall with slam_toolbox and the robot came back within 4 cm. Nav2 plans with Smac 2D and drives with MPPI, and a
Collision Monitor stops at 0.5 m and slows at 1.5 m, with the zone sizes read from a decisions file. A mission state
machine runs pick, drop and dock with a retry rule, and a VDA 5050 3.0.0 bridge, checked against the official
schemas, lets a fleet manager send orders. I also priced it from a measured 0.21 m/s: 3 robots, 1,830-month payback at the
base case, so speed and robot price decide the business case. What is not done yet: the end-to-end navigation and docking runs in the simulator."
