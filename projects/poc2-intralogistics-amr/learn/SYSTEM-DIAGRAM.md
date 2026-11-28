# POC2 system diagram (as of 2026-11-29, night)

The whole factory AMR on one screen: what runs, what talks to what, and where your decisions enter.
Built from the code on `build/poc2-flow2` after the night fixes (Q6-Q8). Simulation only; nothing here runs on a real robot.

```mermaid
flowchart LR
    DASH["Dashboard<br/>(FastAPI, PC)"] -->|VDA 5050 order| MQ["MQTT broker"]
    MQ -->|order| VDA["VDA 5050 bridge"]
    VDA -->|state, ONLINE| MQ
    VDA -->|goToPose per station| NAV["Nav2: BT navigator,<br/>planner, controller"]
    MIS["Mission node<br/>(retry rule P2-4)"] -->|goToPose| NAV
    MIS -->|dock_robot| DOCK["Docking server"]
    DEC["decisions.yaml<br/>(your choices)"] -->|zones| CM
    DEC -->|retry rule| MIS
    NAV -->|cmd_vel_nav| VS["Velocity smoother"]
    REC["Recoveries<br/>(spin, back up)"] -->|cmd_vel_nav| VS
    VS -->|cmd_vel_smoothed| CM["Collision Monitor<br/>(stop 0.5 m, slow 1.5 m)"]
    CM -->|cmd_vel| SIM["Gazebo sim<br/>(world + robot model)"]
    DOCK -.->|cmd_vel, bypasses monitor| SIM
    SIM -->|scan, wheel odom, IMU| LOC["EKF + AMCL<br/>on the saved map"]
    LOC -->|map to base_link pose| NAV
    Q["Factory quote<br/>(offline: p10 + p06x)"] ~~~ DASH
```

14 nodes (15 with the unconnected quote box). Read left to right: an order comes in, Nav2 plans, the speed passes
two filters, the wheels move, the sensors say where the robot is, and Nav2 plans again.

## Legend

| Box | What it is | Files |
|---|---|---|
| Dashboard | Web page on the PC; sends orders, shows the robot's state | `projects/poc-shared/dashboard/app.py` |
| MQTT broker | Message post office for VDA 5050 JSON messages | `projects/poc-shared/docker-compose.yml` (service `broker`) |
| VDA 5050 bridge | Turns orders into Nav2 goals, one station at a time; reports state | `ros2_ws/src/amr_vda5050/` |
| Mission node | Runs pick-up -> drop-off -> dock, N times, with your retry rule | `ros2_ws/src/amr_mission/`, `config/mission*.yaml` |
| Nav2 | Plans a path on the costmap and follows it (MPPI) | `launch/nav.launch.py`, `launch/nav_layout.py`, `config/nav2_params.yaml` |
| Recoveries | Nav2's behaviour server: spin, back up, wait when stuck | same; remapped through the monitor since the night review |
| Velocity smoother | Limits speed and acceleration | `config/nav2_params.yaml` (velocity_smoother) |
| Collision Monitor | Last software check: stops or slows if 4 scan points fall in a zone | `config/collision_monitor.yaml`, zones from `launch/zone_geometry.py` |
| decisions.yaml | Your decisions (zones, retry rule, dashboard fields) | `projects/poc-shared/contracts/decisions.yaml` |
| Docking server | Drives from the staging pose onto the charger | `config/docking.yaml`; safety choice in `learn/DECISION-docking-safety.md` |
| Gazebo sim | The warehouse world (factory world drafted, not yet loaded) and the robot model | `launch/sim.launch.py`, `worlds/`, `models/amr/model.sdf` |
| EKF + AMCL | Fuse wheels + IMU (EKF), then find the robot on the saved map (AMCL) | `launch/localize.launch.py`, `maps/warehouse.yaml` |
| Factory quote | Robots, chargers and rupees for the buyer; runs offline, not part of the robot | `tools/factory_quote.py`, `tools/business_case.py` |

Arrows: solid = runs today (in the sim design); dotted = the docking bypass waiting for your decision; `~~~` =
shown for the full picture, no data link. The bridge and the mission node are two ways to drive the robot; both send goals to the same Nav2, so run
one at a time.

## Not shown, to keep it to one screen

SLAM (used once, in step 2, to build the saved map), the keepout and speed mask servers, the lifecycle managers,
the static transforms, and the TF tree (frames are in `learn/RESTUDY-steps-1-3.md`).
