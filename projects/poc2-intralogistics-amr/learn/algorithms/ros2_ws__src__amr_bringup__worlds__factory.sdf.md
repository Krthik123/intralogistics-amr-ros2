# Algorithm card: ros2_ws/src/amr_bringup/worlds/factory.sdf

**Draft for ship-plan step 4 (night 2026-11-29). Checked with `gz sdf -k` (Valid); never loaded in Gazebo. Flow 1 adopts it only after Karthik's yes.**

## 1. Purpose

Turn the warehouse into a small factory with a parts flow: three machines (two CNC cells and a press) make parts, an assembly line uses them, and the robot carries parts from machine outputs to line infeeds. It does this **without changing any obstacle**, so the map already saved for the warehouse is still a true map and no new SLAM run is needed.

## 2. Inputs and outputs

- Input: none at run time; Gazebo reads the file. Today `sim.launch.py` always loads `warehouse.sdf` (see What breaks).
- Output: a world named `factory` with the same floor, walls and charging dock as the warehouse; machines `machine_cnc_1`, `machine_cnc_2`, `machine_press` (north row, y = 1.5 m); line segments `assembly_line_west`, `_mid`, `_east` (south row, y = -1.5 m); five flat station pads.
- Units: metres, world frame. Map frame = world + (0, 4).

## 3. Algorithm

1. Copy the floor, the four walls, the physics, the systems and the charging dock from `warehouse.sdf` unchanged. `tests/test_factory_stations.py:test_factory_world_keeps_every_warehouse_collision_box`
2. Re-dress the six shelf boxes: same pose and size (2.0 x 0.6 x 1.8 m), new names and colours. North row = machines whose output side faces the aisle; south row = assembly line segments, each with a thin belt visual on top (at 1.8 m, above the lidar plane). The 2 m gaps between segments become walkways. `tests/test_factory_stations.py:test_factory_world_has_machines_line_and_pads`
3. Add five station pads, 0.6 m square and 1 cm high, with no collision: `cnc_1_out`, `cnc_2_out`, `press_out` 0.75 m in front of each machine, and `line_in_mid`, `line_in_east` 0.75 m in front of two line segments. They are below the lidar plane, so the lidar never sees them. `tests/test_factory_stations.py:test_new_visuals_are_inside_old_boxes_or_flat_on_the_floor`
4. Each pad sits where `config/factory_stations.yaml` says, after the map offset. `tests/test_factory_stations.py:test_pads_match_stations_through_the_map_offset`

## 4. Parameters and decisions

- Same collision boxes as the warehouse: chosen so the saved map stays valid (decision of this draft, not Karthik's yet). A new obstacle would need a new SLAM map.
- New visuals only inside the old boxes or flat on the floor: the robot's lidar is a `gpu_lidar` (`models/amr/model.sdf`), a rendering sensor, so a new visual at lidar height could appear in scans that the map does not have. (That a gpu_lidar sees visuals is second-hand, not checked in the Gazebo docs tonight; the rule is safe either way.)
- 0.75 m from a machine or line face to a station centre: robot radius 0.2 m + inflation radius 0.55 m, so the robot can stop there without its centre entering inflated cost.
- World name `factory`: a command that names the world (for example `ros_gz_sim create -world warehouse`) must use `factory` with this file.

## 5. What breaks

- Moving or resizing a machine or line box: the saved map no longer matches; AMCL localizes worse near it and Nav2 plans through or around the wrong place. The test above fails first.
- Adding a tall visual-only model (a sign, a person): it may show up in the scans as an obstacle the map does not have.
- Using it today: `sim.launch.py` has no world argument; adopting this file needs one line there (a `world` launch argument, default `warehouse.sdf`). Not changed tonight because Flow 1 owns that file.
- `tests/test_navigation.py` uses the world name `depot` by default (`AMR_WORLD`), which matches neither world.

## 6. Diagram

```mermaid
flowchart LR
    W[warehouse.sdf] -->|same walls, floor, dock| F[factory.sdf]
    W -->|same 6 boxes, new names| F
    F --> M[3 machines, north row]
    F --> L[3 line segments, south row]
    F --> P[5 flat pads]
    P -->|world + 0,4 = map| S[factory_stations.yaml]
    S -->|free on saved map?| T[test_factory_stations.py]
    W -->|SLAM, once| MAP[maps/warehouse.yaml]
    MAP --> T
```
