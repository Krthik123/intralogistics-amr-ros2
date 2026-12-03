# Algorithm card: tools/radish_to_bag.py

## 1. Purpose

Turn a real indoor robot's laser and wheel-odometry log, recorded years ago by other people, into a ROS 2 bag that the mapping stack (slam_toolbox) can replay exactly like a live robot, so the mapping is tested on real sensor noise and real timing, not only on the simulator's clean sensors.

## 2. Inputs and outputs

Inputs:
- the Intel Research Lab log, a text file in the CARMEN format (one message per line). Downloaded from the URL in `decisions.yaml` (`b8_real_data_settings.radish_intel_log_url`) with `--download`, or given with `--input`.
- `p2_5_real_log` from `decisions.yaml`, which must be `intel_lab`; the converter stops for any other value.
- `--limit N` (optional): read only the first N lines.

Outputs:
- a bag directory (`metadata.yaml` plus a `.db3` SQLite file, rosbag2 version 9) with two topics:
  - `/scan`, `sensor_msgs/msg/LaserScan`, one message per FLASER line: ranges in metres (float32, 180 degree field of view, no-return values set to inf), frame `laser`
  - `/odom`, `nav_msgs/msg/Odometry`, one message per ODOM line: planar pose x, y in metres and yaw in radians (as a quaternion), twist linear x in m/s and angular z in rad/s, frame `odom`, child `base_link`
- printed: the SHA-256 of the log (checked against `radish_intel_log_sha256` in `decisions.yaml`), and the number of scans and odometry messages written

## 3. Algorithm

1. Read `p2_5_real_log` from decisions.yaml. Only `intel_lab` is built here; the Intel log is the one this card converts. `tools/radish_to_bag.py:decision`, `tools/radish_to_bag.py:convert`
2. If `--download` was given, fetch the log once into a staging file of its own (`data/radish/intel.clf.<random>.part`, so two runs at once cannot mix their bytes), check its SHA-256 against the pinned `radish_intel_log_sha256`, and only then rename it to `intel.clf`; a mismatch deletes the part file and stops. A saved `intel.clf`, or a file given with `--input`, is checked the same way. The download is plain http (the https address timed out on 2026-12-03) and Freiburg publishes no checksum, so the pin is the hash of the first download. `tools/radish_to_bag.py:download`, `verify_sha256`
3. Read the file one line at a time with the encoding error policy "replace", so one bad byte does not stop the run. `--limit` counts lines, not messages. `tools/radish_to_bag.py:read_records`
4. Decide what a line is from its first word. Comment lines (starting with `#`), and tags the converter does not use (PARAM and others), are skipped. `tools/radish_to_bag.py:parse_line`
5. For a FLASER line, the second word is the number of beams n. The next n words are the ranges in metres. The six words after them are the laser pose and the odometry pose; the converter keeps the odometry pose (the last three). The last three words are the IPC time, the host name and the logger time; the IPC time is the one used. `tools/radish_to_bag.py:parse_line`
6. For an ODOM line, the next six words are x, y, theta, forward speed tv, turn rate rv and acceleration. The IPC time is the same kind of last-but-two word. `tools/radish_to_bag.py:parse_line`
7. If the field count is wrong, raise an error that names the line number and the first 120 characters, so the bad line can be found with a text editor. `tools/radish_to_bag.py:parse_line`
8. Sort all kept records by timestamp. A bag must be in time order for replay; the sort guarantees that even if the log's lines are out of time order. `tools/radish_to_bag.py:convert`
9. Build each LaserScan. Beams are spread evenly over the 180 degree field centred on straight ahead: `angle_min` = -pi/2, `angle_increment` = pi / (n - 1). Any range at or beyond 81.83 m becomes inf, the ROS convention for no return. `tools/radish_to_bag.py:build_scan`
10. Build each Odometry. The yaw angle theta becomes a quaternion with only z and w set: z = sin(theta/2), w = cos(theta/2). This is the rotation about the vertical axis, the only one a 2-D robot has. Covariances are zero, which means "unknown" to the EKF. `tools/radish_to_bag.py:build_odom`
11. Convert the timestamp from float seconds to nanoseconds as an integer (ROS 2 stores time as integers), and serialise each message with CDR, the binary format ROS 2 uses on the wire. `tools/radish_to_bag.py:to_ros_time`, `tools/radish_to_bag.py:convert`
12. Write each message with the rosbags writer: one connection per topic, one record per message, no ROS install needed. The output folder must not exist, so a previous bag is never overwritten. `tools/radish_to_bag.py:convert`

## 4. Parameters and decisions

- `p2_5_real_log` = `intel_lab` (decisions.yaml). Karthik's decision in block P2-5. The alternative, OpenLORIS, is a private replay and is never converted by this file.
- `radish_intel_log_url` (decisions.yaml). Taken by the coder from the cartographer_ros converter script; the Freiburg host was blocked from the build sandbox, so this must be checked on the PC.
- `LASER_RANGE_MAX_M` = 81.83 m, `LASER_FOV_RAD` = pi (180 degrees), beams from -90 to +90 degrees. 81.83 m is the log's own no-return value (68,313 readings exactly 81.83, none between 30 and 81.83 m; checked on the PC 2026-12-03); 180 degrees is still the coder's assumption, the log gives no field of view (its PARAM lines hold only laser offsets, both 0.0).
- Frame names `laser`, `odom`, `base_link` and topic names `/scan`, `/odom` are coder choices: they match what slam_toolbox expects in its default configuration.
- Bag version 9 (the rosbag2 version that ROS 2 Jazzy writes). Coder choice.
- Licence: the Radish site says the data is available under the Creative Commons Attribution Licence and asks for credit to the authors. The converter does not commit the log; it is downloaded at run time.

## 5. What breaks

- Replay without base_link -> laser: The bag holds no /tf. On replay, `make slam`'s EKF turns /odom into odom -> base_link (config/ekf.yaml odom0), but nothing publishes base_link -> laser (in the sim the robot model does), so slam_toolbox would drop every scan. Step 8 must also run `ros2 run tf2_ros static_transform_publisher --frame-id base_link --child-frame-id laser` with the laser offset from the log's PARAM lines (CodeRabbit, 2026-11-29; not run).

- Wrong beam count or field of view: the walls land at the wrong angles, and slam_toolbox draws a bent map. Check the log's PARAM lines first.
- Range limit too small: real walls at 40 m are dropped as no-return; too large: noise beyond the sensor's range is kept.
- Timestamps not sorted: the replay jumps back in time and the mapper resets; the sort prevents this.
- Odometry yaw wrong sign or units in degrees: the map rotates over time. The yaw in CARMEN logs is radians; a degree value would give a plausible-looking but wrong quaternion.
- Zero covariance: the EKF trusts the odometry completely; a jump or a slip then shows as a jump in the map. Real covariances are a later improvement.
- A cut or altered log: the SHA-256 does not match the pin and the converter stops with "does not match the pinned". A fresh download that fails, or breaks off, is deleted (its `.part` file), so running again downloads anew. A saved `data/radish/intel.clf` or an `--input` file that fails is kept and fails again: delete it, then run with `--download`.
- Output folder left from an earlier run: the converter stops with a message; it never mixes two runs.
- Using a laser pose instead of the odometry pose for `/odom`: the robot appears to drive on the laser's offset path. The converter keeps the odometry pose on purpose.

## 6. Diagram

```mermaid
flowchart LR
    A[CARMEN log] --> B[parse_line: FLASER / ODOM]
    B --> C[sort by time]
    C --> D[build_scan: beams, 81.83 m to inf]
    C --> E[build_odom: pose, yaw to quaternion]
    D --> F[rosbags writer: /scan]
    E --> G[rosbags writer: /odom]
    F --> H[bag directory, rosbag2 v9]
    G --> H
```
