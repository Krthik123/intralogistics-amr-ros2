# Why these choices (Q29, 2026-11-29)

Six parts of POC2, why each was picked, what else could have done the job, the maker's own words, and where
each one falls short. All quotes are from the official pages, read as text on 2026-11-29 (Nav2 docs for Jazzy,
the package READMEs on GitHub, and the VDA 5050 3.0.0 text). Nothing here was re-run on the robot tonight.

```mermaid
flowchart LR
    L["Lidar"] --> SLAM["slam_toolbox: make the map"]
    SLAM --> MAP["map.yaml"]
    W["Wheels + IMU"] --> EKF["EKF: smooth odom"]
    EKF --> AMCL["AMCL: where on the map"]
    MAP --> AMCL
    AMCL --> MPPI["MPPI: follow the path"]
    MPPI -->|cmd_vel| CM["Collision Monitor: slow / stop"]
    L --> CM
    CM --> BASE["Robot base"]
    FM["Fleet manager"] -->|VDA 5050 over MQTT| BR["Bridge"]
    BR -->|goals| MPPI
    BR -->|dock| DOCK["opennav_docking"]
```

## 1. slam_toolbox (making the map)

- **What we use:** `slam_toolbox` in mapping mode (`ros2_ws/src/amr_bringup/config/slam.yaml`), 2D lidar only.
- **Alternatives:** Cartographer (Google, 2D and 3D; second-hand: its repository has seen little work in recent years), RTAB-Map (camera and lidar,
  3D), GMapping (old, ROS 1 era).
- **Maker's words** (README, github.com/SteveMacenski/slam_toolbox, jazzy branch): "The major benefit of this over
  RTab-Map or Cartographer is the maturity of the underlying (but heavily modified) `open_karto` library the project
  is based on. The scan matcher of Karto is well known as an extremely good matcher for 2D laser scans". And on
  lifelong mapping: "being able to map a space, completely or partially, and over time, refine and update that map
  as you continue to interact with the space."
- **Why it fits:** POC2 is a flat factory floor with one 2D lidar, and that is the case Karto's scan matcher is
  praised for above.
- **Honest limit:** 2D only. Shelves at a height the lidar does not see, glass and black surfaces leave holes in
  the map. The "unusable for production" remark about RTAB-Map and Cartographer is the author's own opinion, not
  a measured comparison. Lifelong mapping was not used; POC2 maps once and then localises.

## 2. EKF + AMCL (knowing where the robot is)

- **What we use:** `robot_localization`'s EKF fusing wheel odometry and the IMU (`config/ekf.yaml`, your decision
  `p2_2_ekf_fuses: [wheel_odometry, imu]`), then Nav2's AMCL matching the lidar against the saved map.
- **Alternatives:** AMCL alone on raw wheel odometry; slam_toolbox in localisation mode; a UKF instead of the EKF
  (same package); a fused GPS (outdoors only, not a factory).
- **Maker's words:** robot_localization (Nav2 setup guide, "Smoothing Odometry using Robot Localization"): "The
  robot_localization package is used to provide a fused and locally accurate smooth odometry information from the
  data provided by N odometry sensor inputs" and "These nodes make use of either an Extended Kalman filter
  (ekf_node) or an Unscented Kalman Filter (ukf_node)". AMCL (Nav2 configuration guide): "AMCL implements the
  server for taking a static map and localizing the robot within it using an Adaptive Monte-Carlo Localizer."
- **Why it fits:** the two do different jobs. The EKF gives a smooth `odom -> base_link` that does not jump; AMCL
  gives the `map -> odom` correction that stops drift. This split is the standard Nav2 setup.
- **Honest limit:** AMCL needs a "static map". If pallets move a lot, the scan no longer matches and the pose can
  drift or jump. A badly placed start pose (a "kidnapped robot") is recovered only slowly; the recovery settings
  `recovery_alpha_fast` and `recovery_alpha_slow` are "Default: 0.0" and the AMCL page says "A good value might be 0.1"
  (POC2 leaves them at the default, so random-pose recovery is off). In simulation the wheel and
  IMU data are clean, so the EKF tuning is not tested against real wheel slip.

## 3. MPPI (following the path)

- **What we use:** `nav2_mppi_controller::MPPIController` as `FollowPath` (`config/nav2_params.yaml` line 66),
  behind the Smac 2D planner.
- **Alternatives:** Regulated Pure Pursuit (RPP), DWB (the older Nav2 default), the Graceful Motion Controller,
  and the Rotation Shim in front of any of them.
- **Maker's words** (Nav2 MPPI page): "The new Nav2 MPPI Controller is a predictive controller - a successor to
  TEB and pure path tracking MPC controllers. It uses a sampling based approach to select optimal trajectories,
  optimizing between successive iterations. It contains plugin-based objective functions for customization".
  For the main alternative (Nav2 RPP page): "The Regulated Pure Pursuit controller implements a variation on the
  Pure Pursuit controller that specifically targeting service / industrial robot needs. It regulates the linear
  velocities by curvature of the path to help reduce overshoot at high speeds around blind corners".
- **Why it fits:** MPPI looks ahead and steers around a new obstacle on its own, and its critics (path, goal,
  obstacle) are tuned in YAML, not code.
- **Honest limit:** RPP was built for exactly this kind of industrial robot, and it is simpler to tune and lighter
  on the processor. MPPI scores a large batch of sampled trajectories every cycle (second-hand: it is known to need more CPU than RPP). On a small robot computer that
  matters, and tonight's PC is not a robot computer. MPPI was not compared against RPP in POC2: that is the
  honest gap. An interviewer may ask "why not RPP?", and the true answer is "MPPI was chosen first; RPP is the
  comparison still to run."

## 4. Collision Monitor (slow and stop zones)

- **What we use:** `nav2_collision_monitor` with a slow polygon and a stop polygon built from your P2-3 decision
  (`launch/zone_geometry.py`, `config/collision_monitor.yaml`).
- **Alternatives:** costmap inflation alone (the planner keeps distance but nothing brakes at the last moment); a
  safety-rated laser scanner with built-in fields wired to the motor controller (the real-factory answer).
- **Maker's words** (Nav2 Collision Monitor page): "a node providing an additional level of robot safety. It
  performs several collision avoidance related tasks using incoming data from the sensors, bypassing the costmap
  and trajectory planners, to monitor for and prevent potential collisions at the emergency-stop level." And the
  limit, in the package README (navigation2, jazzy branch): "this node is done at the CPU level with any form of
  sensor. As such, this does not provide hard real-time safety certifications".
- **Why it fits:** it acts on raw sensor data, so a person stepping out from behind a rack is seen even before the
  costmap updates. It is the closest free, simulated stand-in for scanner safety fields.
- **Honest limit:** it is not functional safety. A real factory robot needs a certified safety scanner and
  controller (second-hand: ISO 3691-4 is the standard for driverless industrial trucks); this node only adds a layer on top. POC2 must never be described as "safe
  around people" because of it.

## 5. opennav_docking (driving onto the charger)

- **What we use:** Nav2's Docking Server (`opennav_docking`) with the simple charging dock plugin
  (`config/docking.yaml`).
- **Alternatives:** a hand-written "drive to a pose 0.3 m in front, then creep forward" script; a fixed
  NavigateToPose goal on the dock (no final precise approach).
- **Maker's words** (Nav2 Docking Server page): "The Docking Server in opennav_docking implements a server for
  docking and undocking a robot. This can be from Charging stations (i.e. docks) or non-charging docking locations
  such as the end of a conveyor belt or a pallet. It uses plugin dock implementations for a particular platform
  to enable the framework to generalize to robots of many different kinematic models, charging methods, sensor
  modalities, charging-type".
- **Why it fits:** the same server later handles a conveyor end or a pallet station, which are the factory jobs
  POC2 points at, and the dock database lets more than one dock be listed.
- **Honest limit:** in simulation there is no real charge contact and no detection of a dock marker; the dock pose
  is given, not seen. On a real floor the final approach needs a detected dock (an AprilTag or a lidar shape),
  and that has not been built. See `learn/DECISION-docking-safety.md` for the docking safety call.

## 6. VDA 5050 over MQTT (talking to the fleet manager)

- **What we use:** a bridge (`ros2_ws/src/amr_vda5050/`) that reads `order` and `instantActions` and sends `state`
  and `connection`, JSON over MQTT, version 3.0.0. Field-by-field check: `learn/VDA5050-CONFORMANCE.md`.
- **Alternatives:** a vendor's own fleet API (locks the buyer to one maker); the Open-RMF fleet adapter (ROS
  native; second-hand: VDA 5050 is the one named in German automotive tenders); a plain REST API (no standard
  behind it).
- **Maker's words** (VDA 5050 3.0.0, section 4.1): "The MQTT protocol provides the option of setting a last will
  message for a client. If the client disconnects unexpectedly for any reason, the last will is distributed by the
  broker to other subscribed clients." And: "If the mobile robot disconnects from the broker, it keeps all the
  order information and fulfills the order up to the last released node."
- **Why it fits:** it is the standard that lets robots of different makers share one fleet manager, which is the
  question a factory buyer asks first. MQTT's last will tells the fleet a robot is gone without the robot having
  to say so.
- **Honest limit:**
  - Partial: no factsheet and no visualization message, and edge speed limits are not obeyed (gaps G1 and G6 in the
    conformance note).
  - QoS does not match the standard. Section 4.1: "the MQTT QoS level 0 (Best Effort) shall be used for the topics
    `order`, `instantActions`, `state`, `factsheet`, `zoneSet`, `responses` and `visualization`. QoS level 1 (At
    Least Once) shall be used for the topic `connection`". Our bridge uses QoS 1 on every topic
    (`amr_vda5050/mqtt_link.py` line 20, "every VDA 5050 topic in contracts/mqtt_topics.json is qos 1"). QoS 1 can
    deliver a message twice, which the order logic tolerates (orderUpdateId), but it is not what the standard says.
    Listed as gap G10 in the conformance note.
  - Tested in plain Python against the official schemas only. It has not been run against a real fleet manager.

## Open questions

- G10: switch `order`, `instantActions` and `state` to QoS 0 as the standard says, keeping `connection` at QoS 1?
  This changes the shared contract `projects/poc-shared/contracts/mqtt_topics.json`, so it needs a yes. **Answered by Karthik 2026-11-30 (popup): yes.** Not changed yet.
- MPPI vs RPP: run the side-by-side on the factory mission (time to finish, closest pass to an obstacle, CPU)? **Answered by Karthik 2026-11-30 (popup): yes, queue it.** Needs a session where the simulator may run.
