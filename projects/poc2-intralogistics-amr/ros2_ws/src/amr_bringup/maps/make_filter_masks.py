"""Write the keepout mask and the speed mask (PGM image + YAML map file) for the AMR.

Run from any folder:
    python3 projects/poc2-intralogistics-amr/ros2_ws/src/amr_bringup/maps/make_filter_masks.py

The masks cover a square area of MASK_SIZE_M metres around the map origin. The rectangles
below are placeholders: replace them when the depot map from block P2-2 exists, and keep the
resolution and origin equal to that map's values, or the masks will not line up with it.
The speed percent comes from decisions.yaml (p2_3_slow_and_stop_zones.speed_zone_limit_percent).
"""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "launch"))  # zone_geometry.py lives in launch/

from zone_geometry import load_decisions, safety_settings  # noqa: E402

RESOLUTION_M = 0.05  # metres per pixel, same as the global costmap
MASK_SIZE_M = 20.0  # the square mask is 20 m x 20 m
ORIGIN_M = (-10.0, -10.0)  # world position of the lower-left corner of the image
FREE_VALUE = 255  # keepout mask: white = allowed
KEEPOUT_VALUE = 0  # keepout mask: black = forbidden
FULL_SPEED_PERCENT = 100  # speed mask: background = no speed limit

# Placeholder rectangles in world metres: (x_min, y_min, x_max, y_max).
KEEPOUT_RECTANGLES = [
    (4.0, -2.0, 6.0, 0.0),  # placeholder: a closed storage bay
]
SPEED_RECTANGLES = [
    (-1.0, 3.0, 3.0, 4.5),  # placeholder: an aisle that must be driven slowly
]


def pixel_count() -> int:
    """Image side in pixels: MASK_SIZE_M divided by RESOLUTION_M."""
    return round(MASK_SIZE_M / RESOLUTION_M)


def fill_rectangles(size: int, background: int, value: int, rectangles) -> list[bytearray]:
    """Return rows of pixels (row 0 is the top, the largest y) with the rectangles painted."""
    rows = [bytearray([background]) * size for _ in range(size)]
    for x_min, y_min, x_max, y_max in rectangles:
        for row in range(size):
            world_y = ORIGIN_M[1] + (size - row - 0.5) * RESOLUTION_M  # centre of this row
            if not (y_min <= world_y <= y_max):
                continue
            for col in range(size):
                world_x = ORIGIN_M[0] + (col + 0.5) * RESOLUTION_M  # centre of this column
                if x_min <= world_x <= x_max:
                    rows[row][col] = value
    return rows


def write_pgm(path: Path, rows: list[bytearray]) -> None:
    """Write a binary PGM (P5), the plain grey-image format map_server reads."""
    size = len(rows)
    header = f"P5\n{size} {size}\n255\n".encode("ascii")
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
    size = pixel_count()
    keepout = fill_rectangles(size, FREE_VALUE, KEEPOUT_VALUE, KEEPOUT_RECTANGLES)
    speed = fill_rectangles(size, FULL_SPEED_PERCENT, int(settings["speed_percent"]), SPEED_RECTANGLES)
    write_map("keepout_mask", KEEPOUT_YAML, keepout)
    write_map("speed_mask", SPEED_YAML, speed)
    print(f"wrote keepout_mask and speed_mask: {size} x {size} px at {RESOLUTION_M} m, "
          f"speed zone limit {settings['speed_percent']:.0f} percent")
    return 0


if __name__ == "__main__":
    sys.exit(main())
