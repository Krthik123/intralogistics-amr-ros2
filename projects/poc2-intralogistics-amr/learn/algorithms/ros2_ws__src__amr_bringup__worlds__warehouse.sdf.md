# Algorithm card: ros2_ws/src/amr_bringup/worlds/warehouse.sdf

## 1. Purpose

Describe the warehouse the robot works in: a 16 m by 10 m hall with walls, six shelves in two rows, two stations and a charging dock. It is the stage for mapping, localization and navigation tests.

## 2. Inputs and outputs

- Input: none at run time; Gazebo reads the file when `sim.launch.py` starts it.
- Output: a physics world with static (immovable) models and a sun; the lidar sees the walls and shelves as obstacles.
- Layout (metres, world frame): hall x from -8 to 8, y from -5 to 5; shelves 2.0 by 0.6 by 1.8 m at y = plus or minus 1.5 m, x = -5, -1, 3; station A at (-6, -3.5); station B at (6, 3.5); dock at (-6.5, 4.0); robot start (0, -4).
- Units: metres, seconds; gravity 9.8 m/s².

## 3. Algorithm

1. Set the physics: a fixed 1 ms step with the ODE engine. Each step, Gazebo moves bodies, checks contacts and resolves them. The small step keeps the wheels from sinking into the floor. `ros2_ws/src/amr_bringup/launch/sim.launch.py:generate_launch_description` (the launch that starts this world)
2. Load the systems that do the work: physics, user commands, the scene broadcaster (what the GUI draws), the sensors system (renders and reads sensors, with the Ogre2 engine), and the IMU system. `ros2_ws/src/amr_bringup/launch/sim.launch.py:generate_launch_description`
3. Place the floor and four walls as static boxes. Static means they never move, which keeps the solver cheap. `ros2_ws/src/amr_bringup/launch/sim.launch.py:generate_launch_description`
4. Place the six shelves as static boxes with collision shapes. The lidar's rays hit collision shapes, so shelves must have them; visuals alone are invisible to the lidar. `tools/check_sim_files.py:check_sdf_files` (checks the file parses)
5. Place the two station pads and the charging dock. The pads are visual only (no collision), so the robot drives over them; the dock block has collision. `tools/check_sim_files.py:check_sdf_files`

## 4. Parameters and decisions

- Hall size, shelf positions, stations and dock: coder's layout for the first test. Karthik decides the warehouse layout later through the plan; the values here are not in `decisions.yaml`.
- Physics step 1 ms and real-time factor 1.0: coder defaults.
- Shelf size 2.0 by 0.6 by 1.8 m: a standard bay, coder default.

## 5. What breaks

- A shelf with no collision shape: the lidar sees through it and the map shows empty floor.
- Aisles narrower than the robot (0.36 m body plus the inflation radius Nav2 adds): the robot refuses to pass; this is the break-it drill of block P2-3.
- A step size too large (for example 10 ms): the wheels slip through the floor and the robot falls through the world.
- Gazebo actors are not modelled, so people cannot be in the warehouse yet; the safety test uses a box dropped in the path instead (plan gotcha 6).
- A model name typed twice: Gazebo refuses to load the world with a duplicate-name error.

## 6. Diagram

```mermaid
flowchart TD
    A[warehouse.sdf] --> B[physics 1 ms ODE]
    A --> C[systems: sensors, IMU, GUI]
    A --> D[floor and 4 walls]
    A --> E[6 shelves with collision]
    A --> F[stations A and B, dock]
    E --> G[lidar rays hit shelves]
```
