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


# Half width stays 0.20 m on purpose: the body box is 0.36 m wide (0.18 m each side) and Nav2's
# robot_radius is 0.2 m, so the zones keep a 2 cm margin each side. Narrowing them is Karthik's call.
ROBOT_HALF_WIDTH_M = 0.20  # half of the zone width, metres
ROBOT_FRONT_M = robot_front_m()  # distance from base_link to the front edge, metres (0.25 today)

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


def collision_zone_parameters(decisions: dict[str, Any]) -> dict[str, dict[str, str]]:
    """The two polygon point strings that nav.launch.py puts over collision_monitor.yaml."""
    settings = safety_settings(decisions)
    return {
        "PolygonSlow": {"points": format_points(zone_points(settings["slow_m"], settings["shape"]))},
        "PolygonStop": {"points": format_points(zone_points(settings["stop_m"], settings["shape"]))},
    }
