# Algorithm card: ros2_ws/src/amr_bringup/launch/sim.launch.py

## 1. Purpose

Start the Gazebo warehouse, place the robot in it, and connect its sensors and drive commands to ROS 2 topics, so that the navigation stack can read the lidar and IMU and send velocity commands.

## 2. Inputs and outputs

- Input: launch argument `headless` (text `true` or `false`); the world `worlds/warehouse.sdf` and the robot `models/amr/model.sdf` from the package share folder.
- Output: a running Gazebo world; the robot spawned at x = 0 m, y = -4 m, z = 0.075 m (wheel axle height); ROS topics `/scan` (LaserScan, 10 Hz), `/imu` (Imu, 100 Hz), `/odom` (Odometry, 30 Hz), `/cmd_vel` (Twist, input), `/clock` (time, from the simulator); static transforms `base_link -> laser` and `base_link -> imu_link`.
- Units: metres, seconds; velocity commands in metres per second and radians per second.

## 3. Algorithm

1. Find the package share folder, the world file and the robot file, so the launch does not depend on where it is run from. `ros2_ws/src/amr_bringup/launch/sim.launch.py:generate_launch_description`
2. Build the Gazebo argument text: the world path, plus `-r` to start running, plus `-s` (server only, no window) when `headless` is true. The text is assembled at launch time because the argument is only known then. `ros2_ws/src/amr_bringup/launch/sim.launch.py:generate_launch_description`
3. Start Gazebo through the `ros_gz_sim` launch file. Gazebo runs the physics (1 ms steps) and the sensor models. `ros2_ws/src/amr_bringup/launch/sim.launch.py:generate_launch_description`
4. Spawn the robot from its SDF file with the `create` program, at the start pose. `ros2_ws/src/amr_bringup/launch/sim.launch.py:generate_launch_description`
5. Bridge topics between Gazebo and ROS. The bracket shows direction: `[` Gazebo to ROS for the sensors and clock; `]` ROS to Gazebo for `/cmd_vel`. Each topic has a ROS type and a Gazebo type; the bridge converts the messages. `ros2_ws/src/amr_bringup/launch/sim.launch.py:generate_launch_description`
6. Publish two fixed transforms (`base_link -> laser`, `base_link -> imu_link`). Gazebo's own transform for the odometry is not bridged, so the EKF is the only source of `odom -> base_link`. `ros2_ws/src/amr_bringup/launch/sim.launch.py:generate_launch_description`
7. Set `use_sim_time` on the bridge and transform nodes, so every timestamp follows Gazebo's clock and not the PC's wall clock. `ros2_ws/src/amr_bringup/launch/sim.launch.py:generate_launch_description`

## 4. Parameters and decisions

- `headless`: default `false` (window on). Coder default.
- Spawn pose (0, -4, 0.075): coder default, matches the start point in the world file.
- Transform offsets: laser 0.1 m forward and 0.2 m up; IMU 0.1 m up. Match the robot model.
- Topic names `/scan`, `/imu`, `/odom`, `/cmd_vel`: fixed by Nav2 and the EKF config.

## 5. What breaks

- `use_sim_time` false on one node: its timestamps come from the PC clock, the transforms do not line up, and Nav2 reports "extrapolation into the past". Find it with `ros2 param get <node> use_sim_time`.
- A bridged name that does not match the sensor's `<topic>`: the bridge subscribes to nothing and `ros2 topic hz /scan` shows no rate.
- The spawn pose inside a shelf: Gazebo pushes the robot through the shelf or the robot stays stuck.
- Gazebo with no GPU and no window: the lidar still runs (it is a CPU sensor), but the GUI does not open; use `headless:=true` on a server.
- The `gz_frame_id` values in the model are not honoured by the bridge: the scan arrives with a different frame name and the static transform is not used. This is untested until the PC gate.

## 6. Diagram

```mermaid
flowchart LR
    A[warehouse.sdf] --> B[Gazebo Harmonic]
    C[model.sdf] --> D[create spawns robot]
    D --> B
    B --> E[bridge]
    E --> F[/scan, /imu, /odom]
    G[/cmd_vel] --> E
    E --> H[Nav2 and EKF]
```
