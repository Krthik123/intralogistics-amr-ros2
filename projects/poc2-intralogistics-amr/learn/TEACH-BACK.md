# POC2 teach-back outline (step 9)

Written 2026-11-29. The teach-back is Karthik explaining the whole robot, end to end, to Claude (or a friend) in
about 15 minutes, with no notes except the diagram below. It is the "explaining a robot system end to end" skill of
ship-plan step 9 (`poc-study/poc2/SHIP-PLAN-factory-robot.md` 58).

**Before it** (depth-first rule, 2026-11-29): reread `learn/RESTUDY-steps-1-3.md`, `learn/RESTUDY-steps-4-5.md` and `learn/RESTUDY-steps-6-9.md`,
and do the break-it labs in `learn/labs/` (step 3 Nav2, step 4 factory, step 5 docking; steps 6-9 once each step can run).

## The one diagram to draw from memory

```
 sensors          estimate            plan + act                    safety            wheels
 /scan ─┐                                                                              
 /odom ─┼─► EKF ─► SLAM / AMCL ─► planner (Smac) ─► MPPI ─► smoother ─► Collision ─► /cmd_vel
 /imu ──┘   odom->base_link  map->odom        ▲                          Monitor
                                              │ goal
 fleet manager ─ VDA 5050 / MQTT ─► bridge ─► mission (pick, drop, dock, retry rule) ─► docking server
```

## Outline: 8 parts, about 2 minutes each

1. **The job and the buyer** (1 min)
   - Carry parts from a CNC machine pad to an assembly-line pad, then dock and charge.
   - Who would buy it and why: `quote/factory-quote.md` 71-75 (pays back only in 3-shift, higher-pay plants).

2. **Where things are: frames** (2 min)
   - Draw `map -> odom -> base_link -> laser / imu_link`; name the one publisher of each link.
   - Why two top links: smooth-but-drifting vs correct-but-jumpy. Source: restudy sheet 1, step 1.
   - The slam_toolbox `base_footprint` bug and its fix (`amr_bringup/config/slam.yaml` 1-3).

3. **Building the map and staying on it** (2 min)
   - EKF: wheels give x, y, yaw, speeds; IMU gives yaw and turn rate (`ekf.yaml` 18-32).
   - SLAM: scan matching, pose graph, loop closure; 5 cm cells; result: back within 4 cm (gate P2-2).
   - AMCL on the saved map: particles, weights, resample. Say plainly: stock parameters, not tuned yet.

4. **From goal to wheel command** (2 min)
   - Costmaps: global (map frame, static + obstacle + inflation + keepout/speed) vs local (odom frame, 3 m window).
   - Planner once per goal; MPPI 20 times a second, 2,000 samples, 2.8 s ahead, critics.
   - Stuck: progress checker (0.5 m in 10 s), then recoveries (spin, back up, wait).

5. **Safety** (2 min)
   - Collision Monitor between smoother and wheels; stop at 0.5 m, slow at 1.5 m to 40 %; 4 scan points to trigger.
   - Zone sizes come from `decisions.yaml` through `zone_geometry.py`; worked number: stop zone reaches 0.75 m ahead
     of base_link (0.25 m front + 0.5 m).
   - Three honest gaps: not certified (ISO 3691-4 needs a safety-rated lidar and PLC); docking's `cmd_vel` bypasses
     the monitor (`nav_layout.py` 44-45, decision note `learn/DECISION-docking-safety.md`); zones not measured on a real
     robot (the old 5 cm robot-front mismatch is fixed: both files read the robot model).

6. **The mission and docking** (2 min)
   - State machine: pick_up -> drop_off -> dock; success, cancel, fail; retry rule from P2-4 (2 retries, then abort).
   - Why the logic has no ROS in it (plain-Python tests, 23 passing).
   - Docking: staging pose 0.7 m out, final approach in odom, docked within 5 cm, error measured and logged.

7. **Talking to the factory: VDA 5050** (2 min)
   - Order = nodes and edges with sequence numbers; state goes back; instant actions (cancelOrder; startPause pauses, stopPause resumes).
   - Last will = CONNECTION_BROKEN, orderly stop = OFFLINE; ONLINE retained; bad orders rejected with a named error, never ignored.
   - Checked against the official 3.0.0 schemas. Not a fleet manager; one robot.

8. **What is not real yet and what I would do next** (1 min)
   - Gates still open: P2-3 (10/10 goals, obstacle stop), P2-4 (5 missions with docking), step 6 (fleet order).
   - Next: run those gates, replay the Intel lidar log (step 8), decide the docking-safety option, add a dock detector.

## How it is judged (self-check after, not a quiz)
- Drew the diagram without looking.
- Every number said matched the file (compare with `learn/INTERVIEW-QA.md`).
- Said each honest limit before being asked.
- Stayed near 15 minutes.

Record the session's gaps under "Open questions" at the end of this file.

## Open questions
- (none yet)
