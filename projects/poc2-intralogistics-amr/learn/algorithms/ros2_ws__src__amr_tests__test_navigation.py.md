# Algorithm card: ros2_ws/src/amr_tests/test_navigation.py

## 1. Purpose

Prove on the running robot that navigation works end to end: the robot's sensors are alive, it knows where it is, it reaches ten goals in a row, and it slows and then stops for a box in its path.

## 2. Inputs and outputs

- Inputs: the simulator topics scan (LaserScan, metres) and odom (position and speed), the map to base_link transform, and the cmd_vel topic (speeds in m/s); plus goal poses in map metres and radians.
- Outputs: unittest results, and a box model spawned in the simulator by the test.
- Timing: 90 s for the sensors, 60 s for localization, 120 s per goal, 40 s for the obstacle run.

## 3. Algorithm

1. Start the navigation stack as a child process of the test, so it is shut down when the test ends. `ros2_ws/src/amr_tests/test_navigation.py:generate_test_description`
2. Create one ROS node that keeps the latest scan and odometry and records every speed that cmd_vel carries. `ros2_ws/src/amr_tests/test_navigation.py:Recorder`
3. Spin the node for a while, handling incoming messages, until a condition is true or time runs out. `ros2_ws/src/amr_tests/test_navigation.py:Recorder.spin_for`
4. Test spawn: wait until both a scan and an odometry message have arrived. `ros2_ws/src/amr_tests/test_navigation.py:TestNavigation.test_spawn_scan_and_odometry`
5. Test localize: ask the transform buffer whether map to base_link can be found; this needs AMCL or SLAM from P2-2. `ros2_ws/src/amr_tests/test_navigation.py:TestNavigation.test_localize_map_to_base_link`
6. Build a goal pose: a position and a heading, turned into a quaternion (cosine and sine of half the angle) with the time stamped now. `ros2_ws/src/amr_tests/test_navigation.py:pose`
7. Test reach ten goals: send each goal to the navigator, wait for it to finish or time out, count the successes, and cancel any goal that failed. `ros2_ws/src/amr_tests/test_navigation.py:TestNavigation.test_reach_ten_goals`
8. Test stop for obstacle: write a static box model 2 m in front of the robot to a temporary file and spawn it in the world. `ros2_ws/src/amr_tests/test_navigation.py:TestNavigation.test_stop_for_obstacle`
9. Drive forward at 0.3 m/s by publishing on cmd_vel_smoothed for 40 s, so the Collision Monitor sees the command. `ros2_ws/src/amr_tests/test_navigation.py:TestNavigation.test_stop_for_obstacle`
10. Sort the speeds that came out on cmd_vel: those between 0 and 0.12 m/s + 0.02 margin count as slowed (0.3 times 0.4), those at zero count as stopped. Both must appear. `ros2_ws/src/amr_tests/test_navigation.py:TestNavigation.test_stop_for_obstacle`
11. After shutdown, check that the child processes exited cleanly. launch_testing runs this only from a test class marked with its post-shutdown decorator. `ros2_ws/src/amr_tests/test_navigation.py:TestAfterShutdown.test_exit_codes`

## 4. Parameters and decisions

- GOALS: ten placeholder poses. Replace them with free aisle cells of the depot map in P2-2 before the gate.
- SLOW_RATIO 0.4: must match slowdown_ratio in config/collision_monitor.yaml.
- Timeouts (90, 60, 120, 40 s) and the box at 2 m: coder defaults. The box distance is chosen so the robot starts slowing well before it stops.
- AMR_WORLD (default depot): the Gazebo world name from the simulator.

## 5. What breaks

- Simulator not running: test 4 fails with a message to start it. Nothing else can pass.
- Localization not started (no P2-2): test 5 fails; the goal test then cannot plan.
- A goal inside a wall: that goal fails and is counted as missed, so the 10/10 gate fails. The gate is about the planner, so check the goal list first.
- Stop zone too small or disabled: no zero speed appears, and the box is driven into; the stop check fails.
- Box spawn fails (wrong world name): the subprocess raises, so the obstacle test stops with the error text.
- Gazebo actors do not collide: the box is seen by the lidar but does not physically block the wheels. The test only checks speeds, so a physical bump is not caught here.
- The post-shutdown decorator put on a plain function: launch_testing refuses to load the file ("postcondition_test should decorate test classes"), so none of the tests run. The file was like this from 2026-11-05 to 2026-12-06; CI showed it once its clone step was fixed. The load check that found it lists 4 tests before shutdown and 1 after.

## 6. Diagram

```mermaid
flowchart LR
    T[test start] --> S[spawn: scan and odom]
    S --> L[localize: map to base_link]
    L --> G[10 goals via BasicNavigator]
    G --> O[box spawned 2 m ahead]
    O --> V[drive at 0.3 m/s]
    V --> C[record cmd_vel speeds]
    C --> R{slowed and zero seen?}
```
