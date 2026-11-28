# Reading guide: `zone_geometry.py` (your safety decision turned into shapes)

File: `ros2_ws/src/amr_bringup/launch/zone_geometry.py`, 139 lines. Written 2026-11-29 for a reading session
with Claude; line numbers updated the same night after the robot-front fix (backlog Q7).
Card: `learn/algorithms/ros2_ws__src__amr_bringup__launch__zone_geometry.py.md`.

**Big picture first**: the Collision Monitor (Nav2's last safety check before the wheels) needs two polygons in
front of the robot: inside the slow polygon it slows, inside the stop polygon it stops. You decided the distances
in `decisions.yaml`; this file turns those numbers into polygon corners.

```
 decisions.yaml (P2-3) ─► safety_settings() checks ─► zone_points() corners ─► format_points() text ─► nav.launch.py ─► Collision Monitor
 models/amr/model.sdf ─► robot_front_m() ─┘ (where the robot's nose is)
```

## Lines 1-5: the promise
Turns "Karthik's safety decisions (decisions.yaml, block P2-3)" into zone points (1). PyYAML only, so the launch
file and the tests run the *same* code (3). Every point is in `base_link`: "x forward, y left, metres" (4).

## Lines 15-41: the robot's size, from the robot model
- 15-19: one source of truth. The robot front is measured from the `base_link` collision box in
  `models/amr/model.sdf`; `amr_tests/test_docking.py` checks the dock pose in `docking.yaml` with the *same*
  function, so the safety zones and the dock can no longer disagree about where the robot ends.
  (Before the fix this file said 0.20 m while the model box ends at 0.25 m: the zones were 5 cm shorter past the
  real nose than they looked.)
- 23-35 `robot_front_m()`: collision pose x (0) + half the box length (0.5 / 2) = 0.25 m. No box, or a front
  behind `base_link`, stops the launch with a clear error (29-30, 33-34).
- 38-40 `ROBOT_HALF_WIDTH_M = 0.20`: kept on purpose. The box is 0.36 m wide (0.18 m each side); Nav2's
  `robot_radius` is 0.2 m, so the zones keep 2 cm of margin each side. Narrowing them is your call.
- 41 `ROBOT_FRONT_M = robot_front_m()`: 0.25 today.
- 43 `WEDGE_HALF_ANGLE_DEG = 30.0`: how fast the wedge shape widens. 44: the only two allowed shapes.

## Lines 48-68: finding `decisions.yaml`
Environment variable first (57-60: `POC_DECISIONS_FILE`, then `POC_DECISIONS`), because inside Docker only
`ros2_ws` is mounted (51-53). Otherwise walk up from this file's folder (61-65). Not found -> clear error (66-68).

## Lines 71-80: reading it
`yaml.safe_load` (77), and refuse anything that is not a mapping (78-79). A broken file stops the launch here (72).

## Lines 83-96: `safety_settings()`, the checks (read slowly)
Reads the four P2-3 values (85-89), then refuses bad ones before any robot node starts:
- 90 `if not 0.0 < stop < slow:` stop must be positive and smaller than slow.
- 92 shape must be one of the two allowed.
- 94 speed limit must be 0 to 100 percent.
Today's values (`decisions.yaml` 96-99): slow 1.5 m, stop 0.5 m, `front_rectangle`, 30 %.

## Lines 99-125: `zone_points()`, the geometry
The zone starts at `base_link` (x = 0), so the robot's own body is inside it and its own parts are not mistaken
for obstacles (102-103). It reaches `front + distance` forward (105-106).
- Rectangle (107-113): four corners, 0.2 m each side of the centre line.
- Wedge (114-124): six corners; past the front edge it widens by `distance * tan(30°)` each side (115-116).

Worked example, today's stop zone (rectangle, 0.5 m): reach = 0.25 + 0.5 = 0.75 ->
`[[0.000, 0.200], [0.750, 0.200], [0.750, -0.200], [0.000, -0.200]]`. Slow zone: reach 1.75 m, same width.

```
  y ↑   0.2 ┌──────────── stop ───┐────────── slow ──────────┐
            │ robot │             │                          │
 -0.2       └───────┴─────────────┘──────────────────────────┘──► x
            0      0.25          0.75                       1.75 m
```

## Lines 128-130: `format_points()`
Nav2 takes polygon points as a *string* like `"[[x, y], [x, y]]"`, three decimals.

## Lines 133-139: `collision_zone_parameters()`, the only thing the launch file calls
Returns `PolygonSlow` and `PolygonStop` point strings (137-138). `nav.launch.py` lays them over
`collision_monitor.yaml`, which deliberately holds no points of its own.

## Explain it back in one breath
Your slow and stop distances are checked, turned into rectangles (or wedges) that start at the robot's axle and
reach that far past its nose (measured from the robot model), written as Nav2 point strings, and handed to the
Collision Monitor at launch.
