"""Build maps/plant.pgm + plant.yaml by occupancy-grid mapping with KNOWN poses (no SLAM).

Why: the plant hall is 30 x 15 m with long, feature-poor walls; SLAM drift there would bend the map. In simulation
the true pose is known, so the robot is placed at a grid of free spots in worlds/plant_static.sdf (no people, no
forklift) and both lidar scans are ray-traced from each true pose. Never run this while AMCL or SLAM is running:
the robot is teleported between spots.

Run inside the sim container, with `make sim WORLD=plant_static` up:
    python3 tools/map_from_known_poses.py <output dir>
Map frame = world frame (the robot spawns at the world origin facing +x).
"""

from __future__ import annotations

import math
import pickle
import re
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import rclpy
from sensor_msgs.msg import LaserScan

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "ros2_ws" / "src" / "amr_bringup" / "worlds"))
import make_plant as plant  # noqa: E402  (the layout constants)

RES = 0.05
ORIGIN = (-15.5, -8.0)  # metres, the map's lower-left corner in the world frame
SIZE = (31.0, 16.0)  # metres
LASERS = {"scan": (0.47, 0.32, math.pi / 4), "scan_rear": (-0.47, -0.32, -3 * math.pi / 4)}
FREE_RAY_M = 8.0  # a beam with no return marks free space this far
CLEAR_M = 0.9  # a spot must be this far from every known obstacle box
SETTLE_S = 2.0  # sim seconds to wait after a teleport before a scan counts


def obstacle_boxes():
    """Axis-aligned (x0, x1, y0, y1) boxes of everything in the layout, used only to pick safe spots."""
    boxes = []
    for x, y, sx, sy, _h, _rgb in plant.MACHINES.values():
        boxes.append((x - sx / 2, x + sx / 2, y - sy / 2 - 0.3, y + sy / 2))
    for x, y in plant.CHARGERS.values():
        boxes.append((x - 0.3, x + 0.3, y - 0.2, y + 0.2))
    boxes.append((min(plant.CONVEYOR_X) - 0.25, max(plant.CONVEYOR_X) + 0.25, plant.CONVEYOR_Y - 0.25, plant.CONVEYOR_Y + 0.25))
    for y in plant.RACK_ROWS_Y:
        boxes.append((min(plant.RACK_X) - 1.25, max(plant.RACK_X) + 1.25, y - 0.65, y + 0.65))
    for y in plant.LINES_Y:
        boxes.append((min(plant.TABLE_X) - 1.05, max(plant.TABLE_X) + 1.05, y - 0.42, y + 0.42))
    for x, y in plant.PALLETS:
        boxes.append((x - 0.6, x + 0.6, y - 0.5, y + 0.5))
    jx, jy, _ = plant.PALLET_JACK
    boxes.append((jx - 1.0, jx + 1.0, jy - 0.4, jy + 0.4))
    for x, y, _ in plant.HAND_CARTS:
        boxes.append((x - 0.5, x + 0.5, y - 1.0, y + 1.0))
    for x, y in plant.PILLARS:
        boxes.append((x - 0.23, x + 0.23, y - 0.23, y + 0.23))
    (sx0, sx1), (sy0, sy1) = plant.STAIRS
    boxes.append((sx0, sx1, sy0, sy1))
    return boxes


def safe_spots(step=1.2):
    boxes = obstacle_boxes()
    (x0, x1), (y0, y1) = plant.HALL_X, plant.HALL_Y
    spots = []
    for x in np.arange(x0 + CLEAR_M, x1 - CLEAR_M + 1e-6, step):
        for y in np.arange(y0 + CLEAR_M, y1 - CLEAR_M + 1e-6, step):
            far = all(max(bx0 - x, 0, x - bx1) ** 2 + max(by0 - y, 0, y - by1) ** 2 >= CLEAR_M ** 2
                      for bx0, bx1, by0, by1 in boxes)
            if far:
                spots.append((round(float(x), 2), round(float(y), 2)))
    return spots


def stamp_s(msg) -> float:
    return msg.header.stamp.sec + msg.header.stamp.nanosec * 1e-9


def gz(*args, timeout=10):
    return subprocess.run(["gz", *args], capture_output=True, text=True, timeout=timeout).stdout


def teleport(x, y, yaw):
    req = (f'name: "amr", position: {{x: {x}, y: {y}, z: 0.08}}, '
           f"orientation: {{w: {math.cos(yaw / 2)}, z: {math.sin(yaw / 2)}}}")
    out = gz("service", "-s", "/world/plant/set_pose", "--reqtype", "gz.msgs.Pose", "--reptype", "gz.msgs.Boolean",
             "--timeout", "3000", "--req", req)
    if "true" not in out:
        print("set_pose refused:", out.strip()[:200])


def true_pose():
    """The robot's real pose from Gazebo: (x, y, yaw)."""
    for _ in range(5):
        out = gz("model", "-m", "amr", "-p")
        nums = re.findall(r"^\s+\[([-\d.e ]+)\]$", out, flags=re.M)  # the two vector lines under "Pose"
        if len(nums) >= 2:
            break
        time.sleep(0.5)
    else:
        raise RuntimeError(f"no pose from gz model: {out[-300:]}")
    x, y, _z = (float(v) for v in nums[0].split())
    _r, _p, yaw = (float(v) for v in nums[1].split())
    return x, y, yaw


def main(out_dir: Path):
    rclpy.init()
    node = rclpy.create_node("map_from_known_poses")
    latest = {}
    for topic in LASERS:
        node.create_subscription(LaserScan, topic, lambda m, t=topic: latest.__setitem__(t, m), 10)

    out_dir.mkdir(parents=True, exist_ok=True)
    records = []
    spots = safe_spots()
    print(f"{len(spots)} spots")
    for n, (sx, sy) in enumerate(spots):
        # Scans rendered before the teleport arrive after it (seen: 0.5 s was too short), so only scans stamped SETTLE_S
        # after the newest scan seen before the teleport count.
        rclpy.spin_once(node, timeout_sec=0.2)
        before = max((stamp_s(m) for m in latest.values()), default=0.0)
        teleport(sx, sy, 0.0 if n % 2 == 0 else math.pi / 2)
        latest.clear()
        start = time.monotonic()
        while time.monotonic() - start < 15:
            rclpy.spin_once(node, timeout_sec=0.1)
            if len(latest) == 2 and min(stamp_s(m) for m in latest.values()) >= before + SETTLE_S:
                break
            for topic in [t for t, m in latest.items() if stamp_s(m) < before + SETTLE_S]:
                del latest[topic]
        if len(latest) < 2:
            print("no scans at", sx, sy)
            continue
        bx, by, byaw = true_pose()
        if math.hypot(bx - sx, by - sy) > 0.1:
            print(f"skip ({sx}, {sy}): robot ended at ({bx:.2f}, {by:.2f})")
            continue
        for topic, (lx, ly, lyaw) in LASERS.items():
            scan = latest[topic]
            records.append((bx, by, byaw, lx, ly, lyaw, scan.angle_min, scan.angle_increment,
                            scan.range_min, scan.range_max, np.array(scan.ranges, np.float32)))
        print(f"{n + 1}/{len(spots)}", flush=True)

    with open(out_dir / "records.pkl", "wb") as f:
        pickle.dump(records, f)
    write_map(records, out_dir)


def write_map(records, out_dir: Path):
    """Ray-trace every scan from its true pose into hit and pass-through counts, then threshold."""
    w, h = round(SIZE[0] / RES), round(SIZE[1] / RES)
    hits = np.zeros((h, w), np.int32)
    frees = np.zeros((h, w), np.int32)
    for bx, by, byaw, lx, ly, lyaw, amin, ainc, rmin, rmax, ranges in records:
        ox = bx + lx * math.cos(byaw) - ly * math.sin(byaw)
        oy = by + lx * math.sin(byaw) + ly * math.cos(byaw)
        angles = byaw + lyaw + amin + ainc * np.arange(len(ranges))
        hit = np.isfinite(ranges) & (ranges >= rmin) & (ranges <= rmax)
        length = np.where(hit, ranges, FREE_RAY_M)
        for a, r, is_hit in zip(angles, length, hit):
            d = np.arange(0.0, r - RES, RES / 2)  # stop one cell short of the hit
            cx = np.floor((ox + d * math.cos(a) - ORIGIN[0]) / RES).astype(int)
            cy = np.floor((oy + d * math.sin(a) - ORIGIN[1]) / RES).astype(int)
            ok = (cx >= 0) & (cx < w) & (cy >= 0) & (cy < h)
            cells = np.unique(cy[ok] * w + cx[ok])
            frees.flat[cells] += 1
            if is_hit:
                hx = math.floor((ox + r * math.cos(a) - ORIGIN[0]) / RES)
                hy = math.floor((oy + r * math.sin(a) - ORIGIN[1]) / RES)
                if 0 <= hx < w and 0 <= hy < h:
                    hits[hy, hx] += 1

    occupied = (hits >= 2) & (hits >= 0.3 * frees)
    image = np.full((h, w), 205, np.uint8)  # unknown
    image[frees > 0] = 254
    image[occupied] = 0
    image = np.flipud(image)  # PGM rows go top-down
    with open(out_dir / "plant.pgm", "wb") as f:
        f.write(f"P5\n{w} {h}\n255\n".encode() + image.tobytes())
    (out_dir / "plant.yaml").write_text(
        "image: plant.pgm\nmode: trinary\n"
        f"resolution: {RES}\norigin: [{ORIGIN[0]}, {ORIGIN[1]}, 0.0]\n"
        # free_thresh 0.196, as map_saver writes: an unknown pixel (205) has occupancy 0.196, so a higher value
        # would load every unseen cell (machine interiors, behind walls) as FREE (found 2026-12-02).
        "negate: 0\noccupied_thresh: 0.65\nfree_thresh: 0.196\n"
        "# Made by tools/map_from_known_poses.py in worlds/plant_static.sdf (known poses, no SLAM). Map frame = world.\n",
        encoding="utf-8",
    )
    print("wrote", out_dir / "plant.pgm", f"occupied {int(occupied.sum())} free {int((frees > 0).sum())}")


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--from-records":  # rebuild the map from saved scans, no simulator
        out = Path(sys.argv[2])
        with open(out / "records.pkl", "rb") as f:
            write_map(pickle.load(f), out)
    else:
        main(Path(sys.argv[1]))
