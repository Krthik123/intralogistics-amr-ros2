# Algorithm card: ros2_ws/src/amr_mission/config/mission.yaml

## 1. Purpose

The mission's settings in one file: which dock to charge at, how many full runs to make, and the x, y and yaw of the pick-up and drop-off stations.

## 2. Inputs and outputs

Inputs: a text file the node reads once at start.

Outputs (as read by the code):
- `dock_id`: text, the name of the dock, which must be a name listed in docking.yaml.
- `cycles`: whole number, 1 or more. Five in the gate.
- `stations`: for `pick_up` and `drop_off`, x and y in metres and yaw in radians, all in the map frame.

## 3. Algorithm

1. The node opens this file once, at the start of main, and turns it into the mission config. `ros2_ws/src/amr_mission/amr_mission/mission_logic.py:load_mission_config`
2. Each station becomes a pose with three numbers: x and y put it on the floor, yaw sets which way the robot faces when it arrives. `ros2_ws/src/amr_mission/amr_mission/mission_logic.py:Pose2D`
3. The check refuses the file if a station is missing or cycles is less than 1, so a typo stops the start rather than the drive. `ros2_ws/src/amr_mission/amr_mission/mission_logic.py:load_mission_config`
4. The dock_id is passed on to the docking request, which must match a dock in the docking file; the node then reads that dock's position for the error measurement. `ros2_ws/src/amr_mission/amr_mission/mission_logic.py:load_dock_xy`
5. Each cycle reads the station poses again from this config to build the goals sent to Nav2. `ros2_ws/src/amr_mission/amr_mission/mission.py:MissionRunner._send`

## 4. Parameters and decisions

- `dock_id` charger_1: the coder's placeholder; must match docking.yaml.
- `cycles` 5: from the gate in block P2-4 (five unattended runs). Set by the plan.
- Station poses (pick_up at 2.0, 0.0, yaw 0; drop_off at -2.0, 1.5, yaw 3.14159): placeholders by the coder until the depot map exists (P2-2). Units: metres and radians.
- The retry rule is NOT here; it is in decisions.yaml (P2-4).

## 5. What breaks

- A station placed inside a shelf: Nav2 refuses the goal or the robot tries to drive through the shelf; check the saved map first.
- Yaw in degrees (for example 90 instead of 1.5708): the robot turns many times at the station and arrives facing the wrong way.
- Dock_id typed differently from docking.yaml: the node stops at start with "not listed under docks", which is the intended safe stop.
- Cycles set to 0 or a negative number: the node refuses to start, so the robot never moves by accident.
- Station pose and dock pose in different frames or places: the dock error looks large even when docking worked.

## 6. Diagram

```mermaid
flowchart TD
    Y[mission.yaml] --> D[dock_id]
    Y --> C[cycles]
    Y --> S[stations: pick_up, drop_off]
    S --> P[Pose2D x, y, yaw]
    D --> DK[docking.yaml dock pose]
    P --> G[goals sent to Nav2]
    C --> L[cycle loop]
```
