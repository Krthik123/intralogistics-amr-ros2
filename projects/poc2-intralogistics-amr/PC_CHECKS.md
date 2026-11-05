# PC checks, POC2 intra-logistics AMR

Commands that need the PC (Docker daemon, ROS 2 Jazzy, Gazebo). Each card appends its own heading; nothing here is removed.

## B5

Card B5 builds the docking settings (`ros2_ws/src/amr_bringup/config/docking.yaml`) and the mission node (`ros2_ws/src/amr_mission/`). The mission state machine is tested in plain Python in the cloud (22 tests pass). The checks below need ROS 2 Jazzy on the PC.

Run from the repository root on the PC, after sourcing ROS 2 Jazzy (`source /opt/ros/jazzy/setup.bash`) or inside the POC2 image:

1. Build the mission package (must finish with no errors):

   ```bash
   cd projects/poc2-intralogistics-amr/ros2_ws
   colcon build --packages-select amr_mission --symlink-install
   source install/setup.bash
   ```

2. Run the state machine tests on the PC too (same result as in the cloud):

   ```bash
   python3 -m pytest projects/poc2-intralogistics-amr/ros2_ws/src/amr_mission/test -q
   ```

3. Check the docking file is accepted by the docking server. Start it with the file and look for "unknown parameter" or "failed to load" errors (none expected):

   ```bash
   ros2 run opennav_docking opennav_docking --ros-args --params-file projects/poc2-intralogistics-amr/ros2_ws/src/amr_bringup/config/docking.yaml
   ```

   If the node name or parameter names are rejected, correct docking.yaml and note the change in this file under B5.

4. Run the mission against the simulated robot (needs the P2-1 and P2-2 gates to have passed, and Nav2 active):

   ```bash
   ros2 run amr_mission mission --ros-args \
     -p mission_config:=projects/poc2-intralogistics-amr/ros2_ws/src/amr_mission/config/mission.yaml \
     -p docking_config:=projects/poc2-intralogistics-amr/ros2_ws/src/amr_bringup/config/docking.yaml
   ```

   Expected: five cycles (gate P2-4); each prints a report; each docked cycle prints a position error in metres. Exit code 0 means every cycle ended done.

Not yet run on the PC: steps 1, 3 and 4. Untested: the `opennav_docking` key names in docking.yaml, the `TaskResult` import from nav2_simple_commander, and the station and dock coordinates (placeholders until the depot map is saved).
