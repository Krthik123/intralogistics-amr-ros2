# POC2 video script: 3 min 40 s, with shot list

Written 2026-11-29 for ship-plan step 9 ("3-4 min video", `poc-study/poc2/SHIP-PLAN-factory-robot.md` 58).
**Draft. Nothing here has been recorded.** Shots marked **[NEEDS GATE]** show runs that have not passed yet
(P2-3 navigation and obstacle stop, P2-4 missions and docking, step 6 fleet order); record them only after the gate
passes, and never fake one with an edited clip. Shots marked **[READY]** use things already run on the PC.

Why this shape: the interview research says a short clip of the robot really working, "failures and all", beats
pages of text (`docs/research/offers-2026-11/A-interview-questions.md`, section 5.2, second-hand Reddit quote). So the
video opens with the robot moving within 10 s, shows one honest failure, and ends on what is not real yet.

## Before recording
- Run `make demo-dry-run` and read the commands. `make demo-video` (`tools/record_demo_video.sh`) is **not run yet**;
  its own header warns that on this Wayland desktop x11grab may record the browser black. Fallback in the same
  header: GNOME's recorder (Ctrl+Shift+Alt+R) while running `tools/demo.sh` by hand.
- Note: run `tools/record_demo_video.sh --factory` for the factory story below: it sends `mission_factory.yaml`
  (cnc_1_out -> line_in_mid) instead of the warehouse stations in `mission.yaml` (flag added 2026-11-29, backlog Q8,
  dry-run tested only). The simulator still loads `worlds/warehouse.sdf`, so the picture shows shelves, not machines,
  until `sim.launch.py` can load `worlds/factory.sdf`.
- Screen: 1920x1080, terminal font 16 pt or larger, RViz panels closed except the map view.

## Shot list and voice-over

| # | Time | Shot (what is on screen) | Voice-over (Karthik says) | Status |
|---|---|---|---|---|
| 1 | 0:00-0:10 | Gazebo factory: the robot leaves the CNC machine pad carrying a tote, drives along the aisle | "This robot carries parts from a CNC machine to an assembly line, by itself. It is simulated, and everything you see is open source." | [NEEDS GATE] P2-4 |
| 2 | 0:10-0:25 | Title card: "Factory parts-mover AMR - ROS 2 Jazzy, Nav2, VDA 5050". Then the one-line pipeline diagram (from `learn/INTERVIEW-QA.md` top) | "I'm Karthik, ECE at NIT Trichy. In under four minutes: how it knows where it is, how it plans, how it stays safe, how a factory system sends it jobs, and whether it pays off." | [READY] |
| 3 | 0:25-0:50 | RViz: the map growing during SLAM, then the finished map with walls and 6 shelves | "First the map. Wheel odometry and the IMU go through an extended Kalman filter; slam_toolbox lines up each lidar scan with the last ones and closes the loop. After one lap the robot was back within 4 centimetres of where it started." | [READY] gate P2-2 |
| 4 | 0:50-1:05 | Terminal: `ros2 run tf2_ros tf2_echo map base_link` scrolling; overlay "map -> odom -> base_link" | "On the saved map, AMCL - a particle filter - finds the robot. The frame tree has one publisher per link: AMCL for map to odom, the EKF for odom to the robot." | [READY] checked live 2026-11-27 |
| 5 | 1:05-1:35 | RViz: goal arrow set, green global path, the local costmap rolling around the robot, inflation halo around shelves | "Nav2 plans the whole route with Smac, an A-star family planner, on a costmap where every obstacle is padded by 55 centimetres. MPPI then samples two thousand possible speed sequences twenty times a second and picks the safest one that follows the path." | [NEEDS GATE] P2-3 |
| 6 | 1:35-2:05 | Split screen: Gazebo, a box dropped in the aisle; RViz with the slow (yellow) and stop (red) polygons; a terminal plotting `/cmd_vel` linear.x falling to about 0.12 then 0 | "Safety. A separate Collision Monitor sits just before the wheels. Inside 1.5 metres it cuts speed to 40 percent; inside half a metre it stops. Those two numbers come from a decisions file, not from code. This is a software demo, not a certified safety system." | [NEEDS GATE] P2-3 |
| 7 | 2:05-2:30 | Mission log in a terminal: a failed goal, `RETRY`, then success; then docking log `docked, position error 0.0xx m` | "Things fail. Here the drive-off goal failed; the mission retried by the rule I chose - two retries, then abort and report. Then it docks on the charger and measures how far off it ended." (read the real number) | [NEEDS GATE] P2-4 |
| 8 | 2:30-2:55 | Browser dashboard: send an order; terminal showing the VDA 5050 order JSON with nodes and edges; robot starts moving in Gazebo | "Factories don't drive robots by hand. A fleet manager sends a VDA 5050 order - the German standard - over MQTT. My bridge checks every message against the official 3.0.0 schemas and reports state back, and if the robot drops off the network the broker announces it offline." | [NEEDS GATE] step 6 (image needs paho-mqtt) |
| 9 | 2:55-3:20 | `quote/factory-quote.md` table scrolled: 247-month base payback, then the 3-shift rows | "Does it pay? I priced it. Two robots and a charger: 51 lakh rupees, 247 months to pay back at minimum wage on two shifts. It only beats three years in a plant running three shifts, seven days, with higher-paid movers and a cheaper robot. That tells me who the buyer is." | [READY] |
| 10 | 3:20-3:40 | Text card: "Not real yet" list (from `README.md` 62-70), then the repo link | "What's not real: it's simulated, the safety layer isn't certified, and no real fleet system is connected. Code, tests and every number's source are in the repo. I'm looking for robotics internships - links below." | [READY] |

Total: 3:40.

## Honesty rules for the edit
- Only real runs; cut for time, never stitch a success from two takes.
- If a gate shot is not ready by recording day, replace it with the test output that proves the piece (for example
  shot 7 as `pytest` output of `test_mission_logic.py`) and say "tested, not yet run in the simulator".
- Keep the "software demo, not certified" line in shot 6. It is what a safety engineer listens for.

## After recording
Upload unlisted; put the link in `README.md` and the outreach messages (ship-plan step 9 output: "Repo link + video
ready to send").
