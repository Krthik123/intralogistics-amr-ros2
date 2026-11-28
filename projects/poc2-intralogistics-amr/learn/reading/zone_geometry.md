# Reading guide: `zone_geometry.py` (your safety decision turned into shapes)

File: `ros2_ws/src/amr_bringup/launch/zone_geometry.py`, 115 lines. Written 2026-11-29 for a reading session
with Claude. Card: `learn/algorithms/ros2_ws__src__amr_bringup__launch__zone_geometry.py.md`.

**Big picture first**: the Collision Monitor (Nav2's last safety check before the wheels) needs two polygons in
front of the robot: inside the slow polygon it slows, inside the stop polygon it stops. You decided the distances
in `decisions.yaml`; this file turns those numbers into polygon corners.

```
 decisions.yaml (P2-3) ─► safety_settings() checks ─► zone_points() corners ─► format_points() text ─► nav.launch.py ─► Collision Monitor
```

## Lines 1-5: the promise
Turns "Karthik's safety decisions (decisions.yaml, block P2-3)" into zone points (1). PyYAML only, so the launch
file and the tests run the *same* code (3). Every point is in `base_link`: "x forward, y left, metres" (4).

## Lines 14-21: the numbers that are not your decisions
- 16 `ROBOT_HALF_WIDTH_M = 0.20` and 17 `ROBOT_FRONT_M = 0.20`: robot size. Comment 14-15 says these should be
  measured from the robot model and changed if different. Ask: does the robot model agree? (`config/docking.yaml`
  26 says "Robot body front = base_link + 0.25 m (models/amr/model.sdf box 0.5 m long)", so the two files
  disagree by 5 cm. Worth raising with Claude; the zones are 5 cm shorter past the real nose than they look.)
- 19 `WEDGE_HALF_ANGLE_DEG = 30.0`: how fast the wedge shape widens.
- 20 the only two allowed shapes: `front_rectangle`, `front_wedge`.

## Lines 24-44: finding `decisions.yaml`
Environment variable first (33-36: `POC_DECISIONS_FILE`, then `POC_DECISIONS`), because inside Docker only
`ros2_ws` is mounted (27-29). Otherwise walk up from this file's folder (37-41). Not found -> clear error (42-44).

## Lines 47-56: reading it
`yaml.safe_load` (53), and refuse anything that is not a mapping (54-55). A broken file stops the launch here (48).

## Lines 59-72: `safety_settings()`, the checks (read slowly)
Reads the four P2-3 values (61-65), then refuses bad ones before any robot node starts:
- 66 `if not 0.0 < stop < slow:` stop must be positive and smaller than slow.
- 68 shape must be one of the two allowed.
- 70 speed limit must be 0 to 100 percent.
Today's values (`decisions.yaml` 96-99): slow 1.5 m, stop 0.5 m, `front_rectangle`, 30 %.

## Lines 75-101: `zone_points()`, the geometry
The zone starts at `base_link` (x = 0), so the robot's own body is inside it and its own parts are not mistaken
for obstacles (78-79). It reaches `front + distance` forward (81-82).
- Rectangle (83-89): four corners, 0.2 m each side of the centre line.
- Wedge (90-100): six corners; past the front edge it widens by `distance * tan(30°)` each side (91-92).

Worked example, today's stop zone (rectangle, 0.5 m): reach = 0.2 + 0.5 = 0.7 ->
`[[0.000, 0.200], [0.700, 0.200], [0.700, -0.200], [0.000, -0.200]]`. Slow zone: reach 1.7 m, same width.

```
  y ↑   0.2 ┌──────────── stop ───┐────────── slow ──────────┐
            │ robot │             │                          │
 -0.2       └───────┴─────────────┘──────────────────────────┘──► x
            0      0.2           0.7                        1.7 m
```

## Lines 104-106: `format_points()`
Nav2 takes polygon points as a *string* like `"[[x, y], [x, y]]"`, three decimals.

## Lines 109-115: `collision_zone_parameters()`, the only thing the launch file calls
Returns `PolygonSlow` and `PolygonStop` point strings (113-114). `nav.launch.py` lays them over
`collision_monitor.yaml`, which deliberately holds no points of its own.

## Explain it back in one breath
Your slow and stop distances are checked, turned into rectangles (or wedges) that start at the robot's axle and
reach that far past its nose, written as Nav2 point strings, and handed to the Collision Monitor at launch.
