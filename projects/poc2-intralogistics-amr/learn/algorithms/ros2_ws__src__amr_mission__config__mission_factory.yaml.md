# Algorithm card: ros2_ws/src/amr_mission/config/mission_factory.yaml

**Draft for ship-plan step 4 (night 2026-11-29). Loaded by the real loader in a test; never run with the robot.**

## 1. Purpose

The factory parts mission in the format today's mission node already reads: pick parts at CNC cell 1's output, drop them at the middle line infeed, dock on the charger, five times.

## 2. Inputs and outputs

- Input: none (a data file). Read by `amr_mission/mission_logic.py:load_mission_config` when the mission node gets `-p mission_config:=<path to this file>`.
- Output: `dock_id` charger_1, `cycles` 5, `stations.pick_up` (= `cnc_1_out`, map -5.0, 4.45) and `stations.drop_off` (= `line_in_mid`, map -1.0, 3.55), yaw in radians.

## 3. Algorithm

1. The mission node loads the file; `name` is an extra key the loader ignores, kept so a human and the test know which factory station each slot is. `ros2_ws/src/amr_mission/amr_mission/mission_logic.py:load_mission_config`
2. A test checks both slots are exact copies of the first `parts_flow` pair in `factory_stations.yaml`. `tests/test_factory_stations.py:test_mission_factory_copies_the_first_parts_flow_pair`
3. A test loads it with the real loader, so a format mistake fails before the robot runs. `tests/test_factory_stations.py:test_mission_factory_loads_with_the_real_mission_loader`

## 4. Parameters and decisions

- Only the first parts-flow pair: today's mission node knows one `pick_up` and one `drop_off` per cycle. Running all three pairs needs the mission node to take a list (a later change).
- `cycles: 5`: gate P2-4 asks for five full runs.
- Not added to `amr_mission/setup.py`'s installed files: pass the source path (`/ros2_ws/src/amr_mission/config/mission_factory.yaml` in the container). Adding it is one line when Flow 1 adopts the factory.

## 5. What breaks

- Editing a station here but not in `factory_stations.yaml` (or the other way): the copy test fails.
- Running it in `warehouse.sdf`: the positions are free there too (same boxes), so it runs, but the pads are not drawn.
- Without a running docking server, the third goal (dock) waits forever (break-it lab 5.2).

## 6. Diagram

```mermaid
flowchart LR
    S[factory_stations.yaml parts_flow 1] -->|copied| MF[mission_factory.yaml]
    MF --> L[load_mission_config]
    L --> N[mission node]
    N -->|goToPose| P[pick_up = cnc_1_out]
    P -->|goToPose| D[drop_off = line_in_mid]
    D -->|dockRobotByID| C[charger_1]
    C -->|cycles left?| P
```
