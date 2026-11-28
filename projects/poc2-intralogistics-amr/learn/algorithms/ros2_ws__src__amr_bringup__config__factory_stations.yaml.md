# Algorithm card: ros2_ws/src/amr_bringup/config/factory_stations.yaml

**Draft for ship-plan step 4 (night 2026-11-29). Not read by any ROS node yet; read by the test and copied into `mission_factory.yaml`.**

## 1. Purpose

One list of the factory's stations with plain names (`cnc_1_out`, `line_in_mid`, ...) and their map coordinates, plus the parts flow: which machine output feeds which line infeed. Every other file copies from here, and a test keeps the copies honest.

## 2. Inputs and outputs

- Input: none (a data file).
- Output, per station: `kind` (pick or drop), `x`, `y` in metres and `yaw` in radians, **map frame**. Also `map_from_world_offset` [0, 4], `robot_radius_m` 0.2, and `parts_flow`, a list of pick/drop pairs.

## 3. Algorithm

1. The test reads the saved map (`maps/warehouse.yaml` and its PGM image) the way map_server does in trinary mode: dark pixel = occupied, light = free, grey = unknown. `tests/test_factory_stations.py:SavedMap`
2. For each station: its own cell must be free, and every cell within robot radius + one cell (0.25 m) must be free too, so the robot's whole body fits. `tests/test_factory_stations.py:test_every_station_is_in_free_space_on_the_saved_map`
3. It must also be at least 0.5 m from the nearest occupied cell (measured 0.71-0.79 m on 2026-11-29). `tests/test_factory_stations.py:test_every_station_keeps_clear_of_the_inflation_core`
4. A control: a point inside `shelf_north_mid` must be refused, so a checker that passes everything is caught. `tests/test_factory_stations.py:test_free_space_check_catches_a_station_inside_a_shelf`
5. Every `parts_flow` pair goes from a pick station to a drop station. `tests/test_factory_stations.py:test_parts_flow_uses_known_stations_in_pick_then_drop_order`

## 4. Parameters and decisions

- Stations 0.45 m north or south of the aisle centre line, 0.75 m from a machine or line face: robot radius 0.2 m + inflation radius 0.55 m. Coder's layout, not Karthik's.
- `yaw` pi/2 at machine outputs (facing the machine) and -pi/2 at line infeeds: the robot faces the place it loads or unloads.
- Map frame, not world frame: Nav2 goals and the saved map use it. Offset (0, 4) because SLAM started at the spawn point world (0, -4); the measured clearances (0.71-0.79 m against 0.75 m expected) confirm it.
- `robot_radius_m` must equal `robot_radius` in `nav2_params.yaml`. `tests/test_factory_stations.py:test_robot_radius_matches_nav2`

## 5. What breaks

- A station given in world coordinates: no error anywhere, the robot goes 4 m off (break-it lab 4.2). The pad test catches a mismatch between this file and the pads.
- A station inside a machine: Nav2 cannot plan to it and the mission aborts after its retries (lab 4.1). The free-space test fails first.
- A new map: if the map is rebuilt from another start point, the offset changes and every station must be recomputed.

## 6. Diagram

```mermaid
flowchart LR
    F[factory_stations.yaml] -->|x, y| C{centre cell free?}
    M[saved map PGM] --> C
    C -->|yes| R{all cells within 0.25 m free?}
    R -->|yes| K{clearance >= 0.5 m?}
    K -->|yes| OK[station accepted]
    C -->|no| X[test fails, names station]
    R -->|no| X
    K -->|no| X
    F -->|first parts_flow pair| MF[mission_factory.yaml]
```
