"""Write the keepout mask and the speed mask (PGM image + YAML map file) for the AMR.

Run from any folder:
    python3 projects/poc2-intralogistics-amr/ros2_ws/src/amr_bringup/maps/make_filter_masks.py

The masks cover the same area, origin and resolution as maps/plant.yaml (the plant v2 hall, 2026-12-02), or they
would not line up with it. Keepout = what the 0.2 m lidars cannot see as a whole (rack and table bodies above their
legs, floor pallets, the conveyor between its posts, the stairs, the hand carts). Slow = the forklift lane.
The rectangles come from the layout in worlds/make_plant.py, so moving a rack there moves its keepout here.
The speed percent comes from decisions.yaml (p2_3_slow_and_stop_zones.speed_zone_limit_percent).
"""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "launch"))  # zone_geometry.py lives in launch/
sys.path.insert(0, str(HERE.parent / "worlds"))  # make_plant.py holds the layout

import make_plant as plant  # noqa: E402
from zone_geometry import load_decisions, safety_settings  # noqa: E402

RESOLUTION_M = 0.05  # metres per pixel, same as the global costmap
MASK_W_M, MASK_H_M = 31.0, 16.0  # same as maps/plant.yaml (tools/map_from_known_poses.py SIZE)
ORIGIN_M = (-15.5, -8.0)  # world position of the lower-left corner of the image, same as maps/plant.yaml
FREE_VALUE = 255  # keepout mask: white = allowed
KEEPOUT_VALUE = 0  # keepout mask: black = forbidden
FULL_SPEED_PERCENT = 100  # speed mask: background = no speed limit



def _keepouts():
    """(x_min, y_min, x_max, y_max) world metres for each area the robot must never enter."""
    out = []
    for y in plant.RACK_ROWS_Y:  # two 2.5 x 1.3 m racks per row
        out.append((min(plant.RACK_X) - 1.25, y - 0.65, max(plant.RACK_X) + 1.25, y + 0.65))
    for y in plant.LINES_Y:  # three 2.1 x 0.84 m tables per line, long side along x
        out.append((min(plant.TABLE_X) - 1.05, y - 0.42, max(plant.TABLE_X) + 1.05, y + 0.42))
    out.append((min(plant.CONVEYOR_X) - 0.25, plant.CONVEYOR_Y - 0.25, max(plant.CONVEYOR_X) + 0.25, plant.CONVEYOR_Y + 0.25))
    jack_x, jack_y, _ = plant.PALLET_JACK  # pallet area: two floor pallets (1.2 x 1.0 m) and the pallet jack
    xs = [x for x, _ in plant.PALLETS] + [jack_x]
    out.append((min(xs) - 1.0, plant.HALL_Y[0], max(xs) + 0.7, jack_y + 0.6))
    (sx0, sx1), (sy0, sy1) = plant.STAIRS
    out.append((sx0, sy0, sx1, sy1))
    xs = [x for x, _, _ in plant.HAND_CARTS]
    ys = [y for _, y, _ in plant.HAND_CARTS]
    out.append((min(xs) - 0.6, min(ys) - 1.1, max(xs) + 0.6, max(ys) + 1.1))
    return out


KEEPOUT_RECTANGLES = _keepouts()
# The forklift lane: the robot may cross it, slowly. Lane = the forklift's 1.2 m width plus 0.8 m each side.
SPEED_RECTANGLES = [
    (plant.FORKLIFT_X - 1.4, plant.HALL_Y[0], plant.FORKLIFT_X + 1.4, plant.FORKLIFT_Y[1] + 2.6),
]


def pixel_size() -> tuple[int, int]:
    """Image width and height in pixels: the mask size divided by RESOLUTION_M."""
    return round(MASK_W_M / RESOLUTION_M), round(MASK_H_M / RESOLUTION_M)


def fill_rectangles(size: tuple[int, int], background: int, value: int, rectangles) -> list[bytearray]:
    """Return rows of pixels (row 0 is the top, the largest y) with the rectangles painted."""
    width, height = size
    rows = [bytearray([background]) * width for _ in range(height)]
    for x_min, y_min, x_max, y_max in rectangles:
        for row in range(height):
            world_y = ORIGIN_M[1] + (height - row - 0.5) * RESOLUTION_M  # centre of this row
            if not (y_min <= world_y <= y_max):
                continue
            for col in range(width):
                world_x = ORIGIN_M[0] + (col + 0.5) * RESOLUTION_M  # centre of this column
                if x_min <= world_x <= x_max:
                    rows[row][col] = value
    return rows


def write_pgm(path: Path, rows: list[bytearray]) -> None:
    """Write a binary PGM (P5), the plain grey-image format map_server reads."""
    header = f"P5\n{len(rows[0])} {len(rows)}\n255\n".encode("ascii")
    with open(path, "wb") as handle:
        handle.write(header)
        for row in rows:
            handle.write(bytes(row))


KEEPOUT_YAML = """image: keepout_mask.pgm
mode: trinary
resolution: {res}
origin: [{ox}, {oy}, 0.0]
negate: 0
occupied_thresh: 0.65
free_thresh: 0.196
"""

SPEED_YAML = """image: speed_mask.pgm
mode: raw
resolution: {res}
origin: [{ox}, {oy}, 0.0]
negate: 0
occupied_thresh: 0.65
free_thresh: 0.196
"""


def write_map(name: str, yaml_text: str, rows: list[bytearray]) -> None:
    """Write name.pgm and name.yaml next to this script."""
    write_pgm(HERE / f"{name}.pgm", rows)
    (HERE / f"{name}.yaml").write_text(
        yaml_text.format(res=RESOLUTION_M, ox=ORIGIN_M[0], oy=ORIGIN_M[1]), encoding="utf-8"
    )


def main() -> int:
    settings = safety_settings(load_decisions())
    size = pixel_size()
    keepout = fill_rectangles(size, FREE_VALUE, KEEPOUT_VALUE, KEEPOUT_RECTANGLES)
    speed = fill_rectangles(size, FULL_SPEED_PERCENT, int(settings["speed_percent"]), SPEED_RECTANGLES)
    write_map("keepout_mask", KEEPOUT_YAML, keepout)
    write_map("speed_mask", SPEED_YAML, speed)
    print(f"wrote keepout_mask and speed_mask: {size[0]} x {size[1]} px at {RESOLUTION_M} m, "
          f"speed zone limit {settings['speed_percent']:.0f} percent")
    return 0


if __name__ == "__main__":
    sys.exit(main())
