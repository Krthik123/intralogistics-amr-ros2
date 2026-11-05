# PC checks

Commands that need the PC (Docker, ROS 2 Jazzy, Gazebo, real downloads). Each card appends its own heading. Written by the coder; Karthik or the Tutor runs them in the block's gate.

## B8

Real-log converter: `tools/radish_to_bag.py`, tests in `tests/test_radish_to_bag.py`.

**Sandbox result (2026-11-05):** `python -m pytest tests/test_radish_to_bag.py -q` gave 9 passed (parsing, field checks, bag write and read-back with rosbags 0.11.9, message types). The real Intel log could not be fetched from the sandbox: the egress policy refused the Freiburg host (a 502 on CONNECT, recorded in the agent proxy status). So the real parse and the real bag write are still to run on the PC.

Install (no ROS needed for writing the bag):

```bash
cd projects/poc2-intralogistics-amr
python3 -m venv .venv && . .venv/bin/activate
pip install "rosbags==0.11.9" "numpy" "pyyaml" "pytest"
```

1. Tests: `python3 -m pytest tests/test_radish_to_bag.py -q` (expect 9 passed).
2. Download the Intel log and check its SHA-256 (the script prints it; record it here):
   ```bash
   python3 tools/radish_to_bag.py --download --output data/radish/intel_bag_smoke --limit 500
   ```
   First confirm the URL in `projects/poc-shared/contracts/decisions.yaml` (`radish_intel_log_url`) is live. If it is not, put the working URL there and say so in the PR notes. Check the log's PARAM lines against the constants in `tools/radish_to_bag.py` (beam count, field of view, 81.91 m maximum range).
3. Bag write on the whole log, then the bag must read back with ROS 2 (Jazzy in the Docker image):
   ```bash
   python3 tools/radish_to_bag.py --download --output data/radish/intel_bag
   ros2 bag info data/radish/intel_bag   # expect /scan sensor_msgs/msg/LaserScan and /odom nav_msgs/msg/Odometry
   ```
4. Replay check, with slam_toolbox in the P2-5 gate: `ros2 bag play data/radish/intel_bag --clock`.

Open on the PC: the licence line (Creative Commons Attribution, from the Radish site) must be quoted before the log appears in any public video.
