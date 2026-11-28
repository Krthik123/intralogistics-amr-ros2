"""Turn Karthik's safety decisions (decisions.yaml, block P2-3) into Collision Monitor zone points.

Pure Python with PyYAML only, so the launch file and the tests use the same code.
Every zone point is in the robot's base_link frame: x forward, y left, metres.
"""

from __future__ import annotations

import math
import os
from pathlib import Path
from typing import Any

# Robot footprint used for the zones. TurtleBot 4 is roughly this size; measure it from the
# robot description in block P2-1 and change these two numbers if the measurement differs.
ROBOT_HALF_WIDTH_M = 0.20  # half of the robot's width, metres
ROBOT_FRONT_M = 0.20  # distance from base_link to the front edge, metres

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
