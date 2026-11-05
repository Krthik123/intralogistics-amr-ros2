# Algorithm card: ros2_ws/src/amr_bringup/config/ekf.yaml

## 1. Purpose

Set up the extended Kalman filter (EKF: a running estimate of position and heading that blends a motion model with noisy sensors) that fuses wheel odometry and the IMU into one smooth pose, published as `/odometry/filtered` and as the `odom -> base_link` transform.

## 2. Inputs and outputs

- Input: `/odom` (nav_msgs/Odometry, wheel odometry, 30 Hz from the diff-drive plugin); `/imu` (sensor_msgs/Imu, 100 Hz).
- Output: the pose estimate on `/odometry/filtered` at `frequency` (30 Hz) and the `odom -> base_link` transform.
- Config: 15 true/false flags per sensor, in the order x, y, z, roll, pitch, yaw, vx, vy, vz, vroll, vpitch, vyaw, ax, ay, az.
- Units: metres, radians, metres per second, radians per second, metres per second squared.

## 3. Algorithm

1. Predict: between sensor messages, the filter moves its state (position and velocities) forward with a motion model, and grows its uncertainty by the process noise. The rate is `frequency`, 30 Hz. `ros2_ws/src/amr_bringup/launch/localize.launch.py:ekf_parameters_for_decisions` (the function that loads this file and sets the sensors)
2. Update with wheel odometry: the wheel odometry gives x, y, yaw and forward speed (vx) and turn rate (vyaw). Each reading is compared with the prediction; the gap, weighted by the uncertainty, corrects the state. `ros2_ws/src/amr_bringup/launch/localize.launch.py:ekf_parameters_for_decisions` (sets `odom0_config`)
3. Update with the IMU: only yaw and turn rate are taken, because the IMU's position estimate drifts fast when integrated twice. `ros2_ws/src/amr_bringup/launch/localize.launch.py:ekf_parameters_for_decisions` (sets `imu0_config`)
4. Gravity removal: `imu0_remove_gravitational_acceleration` takes 9.8 m/s² out of the accelerometer reading, so a level robot does not look like it is accelerating. `ros2_ws/src/amr_bringup/launch/localize.launch.py:generate_launch_description` (starts the node with these parameters)
5. Two-D mode: `two_d_mode` forces z, roll and pitch to zero, which is right for a robot on a flat floor. `ros2_ws/src/amr_bringup/launch/localize.launch.py:generate_launch_description`
6. Publish: the filtered pose goes to `/odometry/filtered` and the `odom -> base_link` transform goes to TF. AMCL then adds `map -> odom` on top. `ros2_ws/src/amr_bringup/launch/localize.launch.py:generate_launch_description`

## 4. Parameters and decisions

- `frequency: 30.0` Hz: coder default, matches the wheel odometry rate.
- `odom0_config`, `imu0_config`: the sensor choice is Karthik's decision `p2_2_ekf_fuses` in `projects/poc-shared/contracts/decisions.yaml` (default: both). The launch file turns off the sensor not chosen.
- `imu0_relative: true`: yaw is measured from the first reading, so the start heading is zero. Coder default.
- `two_d_mode`, `odom0_queue_size`, `imu0_queue_size`: coder defaults.

## 5. What breaks

- Wheel odometry only, slip on a smooth floor: yaw drifts, because the wheels turn without the robot turning.
- IMU only: position is not observed at all; the filter reports a pose that drifts forward on its own speed estimate.
- `two_d_mode` off on a flat floor: small noise in roll and pitch leaks into the pose.
- `imu0_remove_gravitational_acceleration` off: a tilted IMU reads a constant offset that the filter treats as motion.
- `frequency` too low for the sensor rate: the filter loses fast turns between samples.

## 6. Diagram

```mermaid
flowchart LR
    A[prediction at 30 Hz] --> B[update with /odom]
    C[/imu at 100 Hz] --> D[update yaw and turn rate]
    B --> E[state: x, y, yaw, speed]
    D --> E
    E --> F[/odometry/filtered]
    E --> G[odom to base_link TF]
```
