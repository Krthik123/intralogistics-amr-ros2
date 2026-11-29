# Algorithm card: ros2_ws/src/amr_bringup/launch/zone_geometry.py

## 1. Purpose

Turn Karthik's two safety distances and the zone shape from decisions.yaml into the corner points of the two Collision Monitor zones, so the robot's safety changes when a decision changes, with no rebuild.

## 2. Inputs and outputs

- Input: decisions.yaml, found by an environment variable (POC_DECISIONS_FILE, then POC_DECISIONS, which the Docker compose file sets) or by walking up from this file's real location. Keys used: slow_distance_m (metres, 1.5), stop_distance_m (metres, 0.5), zone_shape (text: front_rectangle or front_wedge), speed_zone_limit_percent (percent, 0 to 100, 30).
- Output: for each zone, one text string of corner points such as "[[0.000, 0.200], [1.750, 0.200], ...]" in the robot's base_link frame (x forward, y left, metres).
- Robot size: front edge read from the base_link collision box in models/amr/model.sdf (0.25 m today; the same function checks the dock pose in test_docking.py); half-width 0.20 m (body 0.18 m + 2 cm margin, = Nav2 robot_radius); wedge spread angle 30 degrees.

## 3. Algorithm

0. Measure the robot front from the robot model: the base_link collision box's x position plus half its length; no box, a NaN, infinite or non-positive length, or a front behind base_link, stops the launch. `ros2_ws/src/amr_bringup/launch/zone_geometry.py:robot_front_m`
1. Find decisions.yaml: use POC_DECISIONS_FILE or POC_DECISIONS if set (inside Docker only ros2_ws is mounted, so the upward search cannot work there); else go up the folder tree from this file until projects/poc-shared/contracts/decisions.yaml exists; else stop with an error that says to set POC_DECISIONS. `ros2_ws/src/amr_bringup/launch/zone_geometry.py:find_decisions_file`
2. Read the YAML file into a dictionary, and refuse anything that is not a mapping. `ros2_ws/src/amr_bringup/launch/zone_geometry.py:load_decisions`
3. Read the P2-3 block and check the safety rules before any node starts: both distances must be finite numbers, the stop distance must be above zero and below the slow distance (otherwise the zones would be inverted), the shape must be one of the two allowed words, and the speed percent must be between 0 and 100. `ros2_ws/src/amr_bringup/launch/zone_geometry.py:safety_settings`
4. For one distance, build the corners of the zone. The zone starts at base_link (x = 0), so the robot's own body sits inside it, and it reaches the robot's front edge plus the distance. Rectangle: four corners, full width. Wedge: six corners; past the front edge the half-width grows by distance times tan(30 degrees), so the zone fans out, like a torch beam. `ros2_ws/src/amr_bringup/launch/zone_geometry.py:zone_points`
5. Write the corner list as text in the form Nav2 reads for polygon points, with three decimals. `ros2_ws/src/amr_bringup/launch/zone_geometry.py:format_points`
6. Build the two zones for the Collision Monitor: PolygonSlow from the slow distance, PolygonStop from the stop distance, with the same shape. The stop zone is always inside the slow zone. `ros2_ws/src/amr_bringup/launch/zone_geometry.py:collision_zone_parameters`

## 4. Parameters and decisions

- slow_distance_m: 1.5 m. Karthik decided it in block P2-3 ("slow at 1.5 m").
- stop_distance_m: 0.5 m. Karthik decided it in block P2-3 ("stop at 0.5 m").
- zone_shape: front_rectangle. Karthik's choice from the allowed list in P2-3; front_wedge is the other option.
- speed_zone_limit_percent: 30 (percent of maximum speed on the warehouse floor). Coder default, added to decisions.yaml under p2_3 on 2026-11-05. Karthik has not decided it. Used by maps/make_filter_masks.py, not by this file.
- ROBOT_FRONT_M: read from models/amr/model.sdf (0.25 m), one source of truth with docking.yaml since the night review (2026-11-29); it was a typed 0.20 m. ROBOT_HALF_WIDTH_M = 0.20: coder default, 2 cm wider than the body each side; narrowing it is Karthik's call.
- WEDGE_HALF_ANGLE_DEG = 30: coder default, only used by front_wedge.

## 5. What breaks

- stop_distance_m equal to or larger than slow_distance_m: the stop zone would cover more than the slow zone, so the robot stops before it ever slows down. The check refuses this before start-up.
- ROBOT_HALF_WIDTH_M too small: the zone misses the robot's own corners, so a wall beside the robot can slip past the stop zone. Too large: the robot stops for a wall it is not heading toward.
- ROBOT_FRONT_M wrong: the stop point moves by the same amount, so the robot stops about that much early or late against the measured 0.5 m.
- slow_distance_m written as `.inf` or `.nan`: Nav2 would get corners like `[inf, inf]`. The finite check refuses it (found by the Q28 seeded probe, pinned in `tests/test_robustness_seeded.py`).
- zone_shape typed wrongly (for example "wedge"): refused at start-up, so the robot never runs with no zone.
- decisions.yaml not found (wrong folder in the container): the launch stops with a message naming POC_DECISIONS, so nothing runs with silent defaults.

## 6. Diagram

```mermaid
flowchart LR
    D[decisions.yaml] --> L[load_decisions]
    L --> S[safety_settings checks]
    S --> Z[zone_points per distance]
    Z --> F[format_points]
    F --> C[collision_zone_parameters]
    C --> N[nav.launch.py merges]
```
