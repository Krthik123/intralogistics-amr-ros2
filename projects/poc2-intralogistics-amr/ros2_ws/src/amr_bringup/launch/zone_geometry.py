"""Turn Karthik's safety decisions (decisions.yaml, block P2-3) into Collision Monitor zone points.

Pure Python with PyYAML only, so the launch file and the tests use the same code.
Every zone point is in the robot's base_link frame: x forward, y left, metres.
"""

from __future__ import annotations

import math
import os
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

# The robot body, ONE source of truth: the base_link collision box in models/amr/model.sdf.
# docking.yaml's dock pose (robot front 5 cm short of the charger) is checked against the same function
# in amr_tests/test_docking.py, so the safety zones and the dock can no longer disagree about where the
# robot ends. (Night review 2026-11-29: this file said 0.20 m while the model box ends at 0.25 m.)
MODEL_SDF = Path(os.path.realpath(__file__)).parent.parent / "models" / "amr" / "model.sdf"
BODY_LINK = "base_link"


def robot_front_m(model_sdf: Path = MODEL_SDF) -> float:
    """Distance from base_link to the front of the robot body: collision pose x + half the box length."""
    root = ET.parse(model_sdf).getroot()
    link = next((l for l in root.iter("link") if l.get("name") == BODY_LINK), None)
    box = None if link is None else link.find("collision/geometry/box/size")
    if box is None:
        raise ValueError(f"{model_sdf}: {BODY_LINK} needs a collision box to measure the robot front")
    pose = link.find("collision/pose")
    pose_x = float(pose.text.split()[0]) if pose is not None and pose.text else 0.0
    length = float(box.text.split()[0])
    # Q28 seeded probe: a NaN or infinite pose or box length passed "front <= 0" (NaN compares false) and every
    # zone point became nan. The box must have a finite, positive length.
    if not (math.isfinite(pose_x) and math.isfinite(length) and length > 0.0):
        raise ValueError(f"{model_sdf}: {BODY_LINK} collision pose x and box length must be finite, length above 0")
    front = pose_x + length / 2
    if front <= 0.0:
        raise ValueError(f"{model_sdf}: robot front must be ahead of base_link, got {front} m")
    return front


def robot_half_width_m(model_sdf: Path = MODEL_SDF) -> float:
    """Half the width of the base_link collision box (y size / 2), metres."""
    root = ET.parse(model_sdf).getroot()
    link = next((l for l in root.iter("link") if l.get("name") == BODY_LINK), None)
    box = None if link is None else link.find("collision/geometry/box/size")
    if box is None:
        raise ValueError(f"{model_sdf}: {BODY_LINK} needs a collision box to measure the robot width")
    width = float(box.text.split()[1])
    if not (math.isfinite(width) and width > 0.0):
        raise ValueError(f"{model_sdf}: {BODY_LINK} collision box width must be finite and above 0")
    return width / 2


# The zones are 2 cm wider than the body each side, measured from the model like the front, so a new robot body
# cannot leave the zones narrower than itself (plant v2, 2026-12-02: the body grew from 0.36 m to 0.60 m wide).
# Nav2's robot_radius is a different number: the circle around the body corners and lidars.
ZONE_SIDE_MARGIN_M = 0.02
ROBOT_HALF_WIDTH_M = robot_half_width_m() + ZONE_SIDE_MARGIN_M  # half of the zone width, metres (0.32 today)
ROBOT_FRONT_M = robot_front_m()  # distance from base_link to the front edge, metres (0.45 today)

WEDGE_HALF_ANGLE_DEG = 30.0  # how fast a wedge-shaped zone widens with distance, degrees
ZONE_SHAPES = ("front_rectangle", "front_wedge")  # the only allowed zone_shape values
DECISIONS_RELATIVE = Path("projects") / "poc-shared" / "contracts" / "decisions.yaml"


def find_decisions_file() -> Path:
    """Return the path of decisions.yaml.

    POC_DECISIONS_FILE, then POC_DECISIONS, wins when set. Inside Docker the compose file sets
    POC_DECISIONS=/contracts/decisions.yaml (the same variable localize.launch.py and slam.launch.py
    read), and only ros2_ws is mounted, so the upward walk cannot find the file there.
    Otherwise walk up from this file's real location until a folder holds
    projects/poc-shared/contracts/decisions.yaml.
    """
    for variable in ("POC_DECISIONS_FILE", "POC_DECISIONS"):
        override = os.environ.get(variable)
        if override:
            return Path(override)
    here = Path(os.path.realpath(__file__)).parent
    for folder in (here, *here.parents):
        candidate = folder / DECISIONS_RELATIVE
        if candidate.is_file():
            return candidate
    raise FileNotFoundError(
        f"cannot find {DECISIONS_RELATIVE.as_posix()} above {here}; set POC_DECISIONS"
    )


def load_decisions(path: Path | None = None) -> dict[str, Any]:
    """Read decisions.yaml into a dictionary. A YAML error stops the launch here."""
    import yaml  # PyYAML, installed with ROS 2 (python3-yaml)

    path = path or find_decisions_file()
    with open(path, encoding="utf-8") as handle:
        data = yaml.safe_load(handle)
    if not isinstance(data, dict):
        raise ValueError(f"{path} must hold a mapping of decisions")
    return data


def safety_settings(decisions: dict[str, Any]) -> dict[str, Any]:
    """Return the P2-3 block and check it. Wrong values raise before anything starts."""
    block = decisions["p2_3_slow_and_stop_zones"]
    slow = float(block["slow_distance_m"])
    stop = float(block["stop_distance_m"])
    shape = str(block["zone_shape"])
    speed = float(block["speed_zone_limit_percent"])
    # Q28 seeded probe: slow_distance_m .inf passed "0 < stop < slow" and Nav2 got [inf, inf] polygon points.
    if not (math.isfinite(slow) and math.isfinite(stop)):
        raise ValueError(f"slow_distance_m and stop_distance_m must be finite, got stop={stop}, slow={slow}")
    if not 0.0 < stop < slow:
        raise ValueError(f"need 0 < stop_distance_m < slow_distance_m, got stop={stop}, slow={slow}")
    if shape not in ZONE_SHAPES:
        raise ValueError(f"zone_shape must be one of {ZONE_SHAPES}, got {shape!r}")
    if not 0.0 <= speed <= 100.0:
        raise ValueError(f"speed_zone_limit_percent must be 0 to 100, got {speed}")
    return {"slow_m": slow, "stop_m": stop, "shape": shape, "speed_percent": speed}


def zone_points(distance_m: float, shape: str) -> list[tuple[float, float]]:
    """Corners of a zone that reaches distance_m past the robot's front edge.

    The zone starts at base_link (x = 0), so the robot's own body is inside it and the
    scan points from the robot's own parts are not counted as obstacles by mistake.
    """
    front = ROBOT_FRONT_M
    reach = front + distance_m
    if shape == "front_rectangle":
        return [
            (0.0, ROBOT_HALF_WIDTH_M),
            (reach, ROBOT_HALF_WIDTH_M),
            (reach, -ROBOT_HALF_WIDTH_M),
            (0.0, -ROBOT_HALF_WIDTH_M),
        ]
    if shape == "front_wedge":
        widen = math.tan(math.radians(WEDGE_HALF_ANGLE_DEG))
        far = ROBOT_HALF_WIDTH_M + distance_m * widen
        return [
            (0.0, ROBOT_HALF_WIDTH_M),
            (front, ROBOT_HALF_WIDTH_M),
            (reach, far),
            (reach, -far),
            (front, -ROBOT_HALF_WIDTH_M),
            (0.0, -ROBOT_HALF_WIDTH_M),
        ]
    raise ValueError(f"unknown zone shape {shape!r}")


def format_points(points: list[tuple[float, float]]) -> str:
    """Write points the way Nav2 parameters take them: a string like "[[x, y], [x, y]]"."""
    return "[" + ", ".join(f"[{x:.3f}, {y:.3f}]" for x, y in points) + "]"


# Velocity zones (Block 5, 2026-12-02, approved by Karthik): a plain "polygon" stop zone blocks EVERY motion,
# so once a shelf corner sat inside it the robot could not turn or back away and froze for good (10-goal test:
# 0/10). Nav2's "velocity_polygon" picks a sub-zone from the commanded speed, first match wins, in this order:
#   rotation_left/right  |linear| <= ROTATION_LINEAR_MPS and |turn| >= ROTATION_MIN_RPS: a 12-sided ring just
#                        outside the swept body circle (a slow STRAIGHT creep is not turning, so it falls through
#                        to the directional zones and keeps the full decided clearance; CodeRabbit 2026-12-02)
#   translation_forward  driving forward: the decided zone in front (zone_points)
#   translation_backward reversing: the same zone mirrored behind (the body box is centred on base_link)
#   stopped              any speed (Nav2 requires a fallback covering every velocity): the rotation ring
# Every start from rest passes through the rotation sub-zone (the smoother ramps the speed up from 0), so it
# must hold only what the turning body could hit. A square was tried first: its corners reached 0.44 m sideways
# and a wall 0.41 m away blocked every start (second deadlock, 2026-12-02); the ring's widest point is 0.37 m.
# Pattern from Nav2 Jazzy's own params/collision_monitor_params.yaml (VelocityPolygonStop).
VELOCITY_SUB_ZONES = ("rotation_left", "rotation_right", "translation_forward", "translation_backward", "stopped")
ROTATION_LINEAR_MPS = 0.05  # below this forward/backward speed the robot counts as turning on the spot ...
ROTATION_MIN_RPS = 0.1  # ... if it also turns at least this fast (rad/s)
LINEAR_LIMIT_MPS = 1.0  # covers vx_max 0.5 and vx_min -0.35 (nav2_params.yaml) with margin
THETA_LIMIT_RPS = 2.5  # covers wz_max 1.9 (nav2_params.yaml) with margin
# Coder defaults, not Karthik decisions yet: extra room around the swept body circle while turning.
ROTATION_MARGIN_M = {"stop": 0.05, "slow": 0.25}


def swept_radius_m() -> float:
    """Radius of the circle the body corners sweep when the robot turns on the spot."""
    return math.hypot(ROBOT_FRONT_M, ROBOT_HALF_WIDTH_M)


RING_SIDES = 12


def ring(radius: float) -> list[tuple[float, float]]:
    """A 12-sided polygon whose sides just touch a circle of this radius (corners at radius / cos 15 deg)."""
    corner = radius / math.cos(math.pi / RING_SIDES)
    return [(corner * math.cos(2 * math.pi * k / RING_SIDES), corner * math.sin(2 * math.pi * k / RING_SIDES))
            for k in range(RING_SIDES)]


def mirror_behind(points: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """The same zone behind the robot: x becomes -x (order reversed to keep the outline's direction)."""
    return [(-x, y) for x, y in reversed(points)]


def velocity_zone(distance_m: float, shape: str, kind: str) -> dict[str, Any]:
    """One Collision Monitor velocity_polygon: the sub-zone list plus each sub-zone's points and speed range."""
    front = zone_points(distance_m, shape)
    turn = ring(swept_radius_m() + ROTATION_MARGIN_M[kind])
    ranges = {
        "rotation_left": (turn, -ROTATION_LINEAR_MPS, ROTATION_LINEAR_MPS, ROTATION_MIN_RPS, THETA_LIMIT_RPS),
        "rotation_right": (turn, -ROTATION_LINEAR_MPS, ROTATION_LINEAR_MPS, -THETA_LIMIT_RPS, -ROTATION_MIN_RPS),
        "translation_forward": (front, 0.0, LINEAR_LIMIT_MPS, -THETA_LIMIT_RPS, THETA_LIMIT_RPS),
        "translation_backward": (mirror_behind(front), -LINEAR_LIMIT_MPS, 0.0, -THETA_LIMIT_RPS, THETA_LIMIT_RPS),
        "stopped": (turn, -LINEAR_LIMIT_MPS, LINEAR_LIMIT_MPS, -THETA_LIMIT_RPS, THETA_LIMIT_RPS),
    }
    zone: dict[str, Any] = {"velocity_polygons": list(VELOCITY_SUB_ZONES), "holonomic": False}
    for name in VELOCITY_SUB_ZONES:
        points, low, high, theta_low, theta_high = ranges[name]
        zone[name] = {
            "points": format_points(points),
            "linear_min": low,
            "linear_max": high,
            "theta_min": theta_low,
            "theta_max": theta_high,
        }
    return zone


def collision_zone_parameters(decisions: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """The two velocity zones that nav.launch.py puts over collision_monitor.yaml."""
    settings = safety_settings(decisions)
    return {
        "PolygonSlow": velocity_zone(settings["slow_m"], settings["shape"], "slow"),
        "PolygonStop": velocity_zone(settings["stop_m"], settings["shape"], "stop"),
    }
