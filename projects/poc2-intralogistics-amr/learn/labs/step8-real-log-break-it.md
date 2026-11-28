# Step 8 break-it labs: a real lidar log through the same SLAM

**Written 2026-11-29 by night Flow 2 (Q15). NOT RUN.** Step 8 needs two things that wait for Karthik's yes:
installing `rosbags` (pure Python, writes the bag) and downloading the Intel Research Lab log. No simulator is used
in these labs: the bag plays the lidar and the wheels instead of Gazebo.

Words. **Bag** = a ROS recording of topics with their timestamps. **CARMEN log** = the older text format the Intel
log uses (one line per laser scan, `FLASER`, or odometry reading, `ODOM`). **`--clock`** = `ros2 bag play` also
publishes `/clock` from the bag's timestamps, so nodes with `use_sim_time` follow the recording's time.
**Static transform** = a frame link that never changes (here, where the laser sits on the robot).

## Set up (every lab)

Run from `projects/poc2-intralogistics-amr/`. **Catch:** `docker-compose.yml` mounts only `ros2_ws` into the amr
container, so the bag in `data/radish/` must be mounted by hand (`-v`), or the container cannot see it.

```bash
export ROS_DOMAIN_ID=42 GZ_PARTITION=poc2-demo
LAB=$(mktemp -d)                       # saved maps go here; nothing is ever deleted by these labs
ROS="cd /ros2_ws && source /opt/ros/jazzy/setup.bash && source install/setup.bash"
run8() {
  docker compose -f ../poc-shared/docker-compose.yml run --rm \
    -e ROS_DOMAIN_ID=$ROS_DOMAIN_ID -e GZ_PARTITION=$GZ_PARTITION \
    -v "$PWD/data:/data:ro" -v "$LAB:/lab" amr bash -c "$1"
}
```

Make the bag once on the PC (after the yes; the converter refuses an existing output folder, `tools/radish_to_bag.py` 204-205):

```bash
ROS_DOMAIN_ID=$ROS_DOMAIN_ID GZ_PARTITION=$GZ_PARTITION python3 tools/radish_to_bag.py --download --output data/radish/intel_bag
```

Expected: one line, `wrote data/radish/intel_bag: <n> scans on /scan, <m> odometry messages on /odom` (line 237).

| Terminal | Command |
|---|---|
| T1 SLAM + EKF | `run8 "$ROS && ros2 launch amr_bringup slam.launch.py use_sim_time:=true"` |
| T2 laser link | `run8 "$ROS && ros2 run tf2_ros static_transform_publisher --frame-id base_link --child-frame-id laser"` (zero offset; the true offset is in the log's `PARAM` lines, check them) |
| T3 play | `run8 "$ROS && ros2 bag play /data/radish/intel_bag --clock"` |
| T4 save the map | `run8 "$ROS && ros2 run nav2_map_server map_saver_cli -f /lab/intel_map"` (when T3 ends) |

Normal run, to compare with: `$LAB/intel_map.pgm` shows the Intel lab, a square ring of corridors with rooms off it.
Where the walls come out doubled, the scan matcher lost track; where they are single and sharp, loop closure worked.

---

## Lab 8.1 No laser link (skip T2)

**Break:** start T1 and T3 only.

**What you will see (expected):** the bag plays, but no map is ever published (`ros2 topic echo /map --once` waits
forever) and slam_toolbox prints message-filter warnings that `/scan` messages in frame `laser` are being dropped.
T4 has nothing to save.

**Restore:** start T2, then play the bag again (T3).

**Lines that explain it:** `tools/radish_to_bag.py` 7-8: "The bag holds no /tf: on replay the EKF of slam.launch.py
makes odom -> base_link from /odom, and a static base_link -> laser transform must be published by hand"; 154
`frame_id=LASER_FRAME` (every scan says "I was measured in frame laser"). `launch/slam.launch.py` 33-34: "slam_toolbox
needs that transform; without it every scan is dropped ("queue is full")". In the sim the robot model and
`sim.launch.py` provide base_link -> laser; a raw recording does not.

---

## Lab 8.2 Play without `--clock`

**Break:** T3 as `run8 "$ROS && ros2 bag play /data/radish/intel_bag"` (no `--clock`), with T1 and T2 running.

**What you will see (expected):** again no map. T1's nodes run on simulated time (`use_sim_time:=true`), but nothing
publishes `/clock`, so their time stays at zero, while every scan is stamped with its 2003 time from the log.
Transforms and scans never line up in time, and slam_toolbox drops the scans or waits.

Second break: T1 with `use_sim_time:=false` and T3 without `--clock`. Now the nodes use the PC's 2026 wall clock and
the scans say 2003: TF lookups fail with extrapolation errors ("into the past").

**Restore:** T1 with `use_sim_time:=true`, T3 with `--clock`.

**Lines that explain it:** `launch/slam.launch.py` 57-58 (`use_sim_time` default `"true"`, "true uses the /clock
topic from Gazebo"; for a bag, `--clock` takes Gazebo's place) and 42 (the EKF gets the same clock setting as the
mapper). `tools/radish_to_bag.py` 140-143 `to_ros_time` (the log's own seconds become the message stamp) and 220
(the bag's record time is that same stamp).

---

## Lab 8.3 A short log (the first 500 lines)

**Break (PC, a new output folder because the converter never overwrites):**

```bash
ROS_DOMAIN_ID=$ROS_DOMAIN_ID GZ_PARTITION=$GZ_PARTITION python3 tools/radish_to_bag.py --input data/radish/intel.clf --output data/radish/intel_bag_500 --limit 500
```

(`--download` already saved the log there: `tools/radish_to_bag.py` 235 downloads to `DATA_DIR / "intel.clf"`.)
Then T3 with `/data/radish/intel_bag_500`, and T4 to `/lab/intel_map_500`.

**What you will see (expected):** a small piece of the map, one corridor or two, with no loop closed: the robot never
came back to a place it had seen, so nothing pulls the drift out. Compare it with the full map: same start, but the
full run's walls are straighter after each loop.

**Restore:** nothing to undo; the full bag is untouched.

**Lines that explain it:** `tools/radish_to_bag.py` 129-138 `read_records(path, limit)` stops after `limit` lines;
198 records are sorted by time before writing; 204-205 the output-folder check. Restudy sheet steps 1-3, step 2:
loop closure is what makes a long map consistent.

## Sources

`ros2 bag play --clock` and `static_transform_publisher --frame-id/--child-frame-id`: ROS 2 Jazzy docs (docs.ros.org,
"Recording and playing back data" and "Writing a static broadcaster"), second-hand from memory, check `--help` in
the image. Intel log licence and URL: `tools/radish_to_bag.py` 10-12 and `projects/poc-shared/contracts/decisions.yaml` 134
("unverified on the PC").
