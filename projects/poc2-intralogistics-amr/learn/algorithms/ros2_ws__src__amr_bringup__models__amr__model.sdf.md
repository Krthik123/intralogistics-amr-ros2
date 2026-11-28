# Algorithm card: ros2_ws/src/amr_bringup/models/amr/model.sdf

## 1. Purpose

Describe the POC2 robot for Gazebo: its body and wheels (so it can drive and collide), a caster (so it stands level), a 2-D lidar and an IMU (so it senses the warehouse), and the diff-drive plugin (so a velocity command moves it and reports its odometry).

## 2. Inputs and outputs

- Input: velocity commands on `/cmd_vel` (Twist: linear x in m/s, angular z in rad/s), bridged from ROS.
- Output: lidar scans on `/scan` (360 samples per turn, range 0.12 to 12 m, 10 Hz); IMU on `/imu` (100 Hz); odometry on `/odom` (30 Hz, pose and speed of `base_link` in `odom`).
- Physical size: body 0.50 m long, 0.36 m wide, 0.10 m high; wheels 0.15 m across (radius 0.075 m) at 0.34 m track; mass 20 kg for the body, 1 kg per wheel.
- Units: metres, kilograms, radians, seconds.

## 3. Algorithm

1. Build the body as a box collision and a visible box, with its origin at the wheel axle height. The collision box is what other objects push against. `ros2_ws/src/amr_bringup/launch/sim.launch.py:generate_launch_description` (the spawn that places this model)
2. Add two wheels as cylinders, rotated so their axle runs across the robot, joined to the body by revolute joints. A revolute joint lets the wheel turn about one axis only. `ros2_ws/src/amr_bringup/launch/sim.launch.py:generate_launch_description`
3. Add a caster, a sphere at the rear, on a fixed joint. It touches the floor and keeps the body level; it has no drive. Its collision surface has zero friction (`mu` and `mu2` = 0), so it slides like a free-rolling caster instead of dragging. `ros2_ws/src/amr_bringup/launch/sim.launch.py:generate_launch_description`
4. Add the lidar (sensor type `gpu_lidar`, the ray-cast lidar Gazebo Harmonic computes on the graphics card) on a `laser` link, 0.2 m up, and the IMU on `imu_link`, 0.1 m up. Each sensor carries its noise model: lidar range noise with a standard deviation of 0.01 m; gyro 0.002 rad/s; accelerometer 0.017 m/s². `tools/check_sim_files.py:check_sensor_noise`
5. Attach the diff-drive plugin. Gazebo turns the two wheel joints to match the commanded speeds: each wheel's speed is the linear speed plus or minus half the turn rate times the track, divided by the wheel radius. The plugin integrates the wheel turns into a pose and publishes it as odometry. `ros2_ws/src/amr_bringup/launch/sim.launch.py:generate_launch_description` (the bridge that carries `/odom` and `/cmd_vel`)
6. The noise values are added on each sensor reading: a random number from a normal distribution with the given standard deviation is added to every sample. `tools/check_sim_files.py:check_sensor_noise` (checks the tag is there)

## 4. Parameters and decisions

- Wheel radius 0.075 m, track 0.34 m: coder default for a small robot; must match the diff-drive plugin tags.
- Lidar: 360 samples, 10 Hz, range 0.12 to 12 m; noise 0.01 m. Coder default.
- IMU: 100 Hz; gyro noise 0.002 rad/s; accelerometer noise 0.017 m/s². Coder default for a cheap MEMS sensor, not measured.
- The Gazebo diff-drive plugin has no noise tag. The wheel odometry has no noise in this sim (see What breaks).
- Robot mass and inertia: coder defaults.

## 5. What breaks

- Track or wheel radius different from the plugin tags: the robot drives in a curve it is not commanded to, and odometry reports a different distance than the wheels actually cover.
- Wheel too small or too low: the body sits in the floor and jitters.
- A sensor with no noise tag: it reports perfect data, so the EKF and AMCL look better than they will on hardware.
- Wheel odometry without noise: the EKF has nothing to correct against the IMU, so the fused pose looks perfect and the gate passes for the wrong reason. This is the main gap of this sim; it must be stated in the README.
- Caster friction back at the default: the fixed caster drags, the wheels slip, and wheel odometry drifts by metres (seen on the PC on 2026-11-08; frictionless brought it to 3 cm after a spin and a 3 m run).
- Sensor type `lidar` instead of `gpu_lidar`: no scans arrive on `/scan` in this Gazebo Harmonic setup, so SLAM and AMCL get nothing.
- Lidar too close to the body: the first ring of samples hits the robot itself.

## 6. Diagram

```mermaid
flowchart LR
    A[/cmd_vel] --> B[diff-drive plugin]
    B --> C[left and right wheel joints]
    C --> D[body moves]
    D --> E[odometry on /odom]
    D --> F[lidar with noise on /scan]
    D --> G[IMU with noise on /imu]
```
