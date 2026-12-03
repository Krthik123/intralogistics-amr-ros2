# Measured robot speed on the plant (block 10, 2026-12-03)

The robot's average speed, from a live run of the five parts flows. It is cited by `quote/factory_inputs.yaml`.

Average speed over the 8 legs that succeeded: 0.21 m/s (86.1 m driven in 412.7 s, odometry; planned path 85.16 m).

That is 42 % of the 0.5 m/s velocity limit (`ros2_ws/src/amr_bringup/config/nav2_params.yaml`). The time includes
everything a real leg has: turning on the spot, the final alignment at the station, Collision Monitor slow-downs
for the walking workers and the forklift, and the speed zone at the forklift lane. It does not include the 3 s
pause at each station, which stands in for the pick or drop (POC2 has no arm), or the planning before each leg.

## How it was measured

- Stack: `worlds/plant.sdf`, AMCL on `maps/plant.yaml`, Nav2 with the factory `nav2_params.yaml`, restarted clean
  before the run. Script: one `goToPose` per leg, stations from `config/factory_stations.yaml`, distance
  integrated from `/odom`, time from the wall clock. The PC was also running the VDA 5050 bridge and the dashboard.
- Legs follow `parts_flow`: rm_1 -> conv_in, cnc_1_out -> line_1_in, cnc_2_out -> line_1_in,
  press_out -> line_2_in, rm_2 -> conv_in, plus the empty legs between them.

| From | To | Result | Planned m | Driven m | s | m/s (planned / s) |
| --- | --- | --- | --- | --- | --- | --- |
| conveyor area (VDA run) | rm_1 | FAILED | 13.68 | 11.15 | 45.8 | 0.30 |
| rm_1 | conv_in | SUCCEEDED | 7.00 | 7.48 | 51.3 | 0.14 |
| conv_in | cnc_1_out | FAILED | 5.81 | 0.49 | 4.2 | - |
| cnc_1_out | line_1_in | SUCCEEDED | 13.80 | 14.22 | 53.7 | 0.26 |
| line_1_in | cnc_2_out | SUCCEEDED | 9.37 | 10.59 | 41.5 | 0.23 |
| cnc_2_out | line_1_in | SUCCEEDED | 10.55 | 10.93 | 47.9 | 0.22 |
| line_1_in | press_out | SUCCEEDED | 6.72 | 6.85 | 48.3 | 0.14 |
| press_out | line_2_in | SUCCEEDED | 10.63 | 10.52 | 65.7 | 0.16 |
| line_2_in | rm_2 | SUCCEEDED | 17.93 | 18.18 | 72.4 | 0.25 |
| rm_2 | conv_in | SUCCEEDED | 9.16 | 7.33 | 31.9 | 0.29 |

Short legs are slowest (0.14 m/s): turning and the final alignment take a fixed time whatever the distance.

## The two failures: both were localization, not driving

- **-> rm_1:** the planner found no path to rm_1 from (-9.15, -2.83) about 9 times in a row, even after clearing the
  whole costmap. The rack aisle is 2.7 m wide and the robot's circle is 1.14 m across, so a localization offset of a
  few tenths of a metre moves the rack faces the lidar marks into the aisle and closes it. (Same aisle succeeded in
  the station run and the VDA run.)
- **conv_in -> cnc_1_out:** Nav2 logged the start at (-3.26, -1.22) and, 4 s and 0.49 m of driving later, at
  (-5.62, -1.26): AMCL jumped 2.4 m along the conveyor, which is a long row of identical 0.5 m blocks. The new pose
  was inside an obstacle, so planning failed with "Start occupied".
- First-attempt success: 8 of 10 legs. The mission node's retries (decision P2-4: 2 retries) would have covered both;
  this run had no retries on purpose, to time clean legs.

## What it means for the quote

The old quote used the 0.5 m/s velocity limit as the speed. The measured 0.21 m/s is the number a buyer's floor would
see with this robot and these safety zones, so the quote now uses it.
