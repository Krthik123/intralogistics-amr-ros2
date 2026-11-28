# Algorithm card: tests/test_factory_stations.py

## 1. Purpose

Prove the factory draft (ship-plan step 4) is safe to try before any simulator starts: every station fits in free space on the saved map, the factory world keeps the warehouse's obstacles so that map is still true, the pads sit where the stations say, and the mission file is a faithful copy.

## 2. Inputs and outputs

- Input: `config/factory_stations.yaml`, `maps/warehouse.yaml` + `warehouse.pgm`, `worlds/factory.sdf`, `worlds/warehouse.sdf`, `config/nav2_params.yaml`, `launch/sim.launch.py`, `amr_mission/config/mission_factory.yaml`. All read only.
- Output: 13 pytest results in under 1 s. No ROS, no Docker.
- Run: `python3 -m pytest projects/poc2-intralogistics-amr/tests/test_factory_stations.py -q` from the repo root.

## 3. Algorithm

1. Read the PGM image byte by byte (header, then one byte per cell, top row first) and turn each value into free, occupied or unknown with the map's own thresholds. `tests/test_factory_stations.py:read_pgm`, `tests/test_factory_stations.py:SavedMap`
2. Map point to cell: column = (x - origin x) / resolution, row from the bottom = (y - origin y) / resolution. `tests/test_factory_stations.py:SavedMap`
3. For each station, its cell and every cell within 0.25 m must be free; clearance to the nearest occupied cell must be at least 0.5 m. `tests/test_factory_stations.py:test_every_station_is_in_free_space_on_the_saved_map`
4. Control case: a point inside a shelf must be refused. `tests/test_factory_stations.py:test_free_space_check_catches_a_station_inside_a_shelf`
5. Collect every box collision in both worlds (model pose + local pose, size) and require the two sorted lists to be equal. `tests/test_factory_stations.py:collision_boxes`
6. Any visual-only model must be flat (top at most 2 cm). `tests/test_factory_stations.py:test_new_visuals_are_inside_old_boxes_or_flat_on_the_floor`
7. Each `pad_<name>` pose + offset (0, 4) equals station `<name>`; the offset matches the spawn point in `sim.launch.py`. `tests/test_factory_stations.py:test_pads_match_stations_through_the_map_offset`
8. `mission_factory.yaml` equals the first parts-flow pair and loads with the real loader. `tests/test_factory_stations.py:test_mission_factory_loads_with_the_real_mission_loader`

## 4. Parameters and decisions

- Unknown cells count as blocked: the inside of a shelf is unknown on a SLAM map (the lidar never sees inside), and a goal there must fail the test.
- 0.25 m body check (radius 0.2 + one 0.05 m cell) and 0.5 m clearance: coder's thresholds, below the 0.75 m the layout gives.
- Adding pose parts is exact only because every yaw in these worlds is 0; a rotated model would need a real transform.
- Standard-library XML parser on repo files only (trusted input), same as `tools/check_sim_files.py`.

## 5. What breaks

- A rebuilt map with a different origin: stations fail the free test until recomputed. That is the point.
- A rotated box in either world: `collision_boxes` adds angles instead of transforming; the comparison stays correct (same in both) but positions would be wrong for other uses.
- What it does not prove: that Nav2 really reaches each station, or that Gazebo loads the world. Those need the simulator (`gz sdf -k` only checks the file).

## 6. Diagram

```mermaid
flowchart LR
    PGM[warehouse.pgm + yaml] --> SM[SavedMap]
    ST[factory_stations.yaml] --> FREE[free-space and clearance tests]
    SM --> FREE
    WW[warehouse.sdf] --> CB[collision_boxes]
    FW[factory.sdf] --> CB
    CB -->|equal?| SAME[map still valid]
    FW --> PADS[pads = stations + 0,4]
    ST --> PADS
    ST --> MF[mission_factory copy test]
```
