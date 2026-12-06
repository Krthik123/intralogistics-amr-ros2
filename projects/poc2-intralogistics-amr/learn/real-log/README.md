# Block 11: the POC2 SLAM on a real lidar recording (2026-12-03)

![Map built from the Intel Research Lab log](intel_map-2026-12-03.png)

Data: the Intel Research Lab log (`intel_lab` in the Radish robotics data set repository). Thanks go to Dieter Fox for
providing this data. Licence and sources: "Data credit" below.

**Result:** the same `slam.launch.py` (EKF + slam_toolbox, `config/slam.yaml` unchanged) that maps the Gazebo plant
built a 40 x 34 m map of the Intel Research Lab from a real 2003 robot: the ring of corridors with rooms off it is
there, walls are single lines, and the ring closes. 42 graph optimisations ran (Ceres solver runs in the log), one
after each loop closure.

## What went in

| Item | Value |
| --- | --- |
| Log | Intel Research Lab, CARMEN format, `http://ais.informatik.uni-freiburg.de/slamevaluation/datasets/intel.clf`, 16,433,447 bytes, sha256 `8db0ad62...abfe7b` (pinned in `decisions.yaml`) |
| Content | 13,631 laser scans (180 readings each), 26,915 odometry readings, 2,691 s (45 min) |
| Bag | `tools/radish_to_bag.py`: `/scan` + `/odom`, no `/tf`; zero `base_link -> laser` transform (the log's `PARAM robot_frontlaser_offset 0.0`) |
| Replay | `ros2 bag play --clock --rate 3` (about 15 min), `use_sim_time:=true` |
| Dropped scans | 838 of 13,631 ("queue is full": the scan arrived before the EKF's transform for its time); slam_toolbox only uses a scan every 0.5 m or 0.5 rad anyway |

## What the real data showed that the sim never did

- **The no-return value was wrong.** The converter assumed 81.91 m; the log uses 81.83 m (68,313 readings, none
  between 30 m and 81.83 m). With the guess, every "nothing there" beam would have become a fake wall 81.8 m away.
  Fixed in commit `ac67988`. The sim never shows this: Gazebo's lidar reports `inf` cleanly.
- **The left and right corridors come out bent**, though the real building's corridors are straight. Odometry
  heading drift that scan matching only partly removed. Suspects, untested: the beam spacing (the converter spreads
  180 beams over exactly 180 degrees, pi/179 each; the usual reading for this log is 1 degree each, -90 to +89),
  the 3x replay rate with dropped scans, and `loop_search_maximum_distance: 3.0` (stock) for a 40 m loop.
- **Glass and open doors:** the grey fans of rays in the rooms (top right most) are long readings through doors
  and windows: real-world noise the Gazebo boxes never produce.

## Not done

- No ground truth for this log here, so no error number; the bend is judged by eye against the known lab layout.
- Labs 8.1-8.3 (`learn/labs/step8-real-log-break-it.md`) not run.

## Data credit

Checked 2026-12-06:

- The Radish home page (https://radish.sourceforge.net/) says "Data Sets are made available under the Creative
  Commons Attribution Licence" and asks for this line in published results: "Thanks go to [provider] for providing
  this data."
- MIT's mirror of Radish lists the `intel_lab` record with author "Fox, Dieter" and rights "CC0 1.0 Universal",
  issued December 7, 2010 (https://dspace.mit.edu/handle/1721.1/62287).
- The credit used with the map, which meets both licences: "Thanks go to Dieter Fox for providing this data."
- Not read: the Freiburg page that the log was downloaded from timed out twice, and the Radish data set listing
  (cres.usc.edu) has an expired certificate.
