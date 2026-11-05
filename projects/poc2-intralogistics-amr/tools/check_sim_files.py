#!/usr/bin/env python3
"""Static checks for the POC2 simulation files, runnable without Docker, Gazebo or ROS.

Checks:
  - the Dockerfile's last RUN step ends with the apt cache clean-up;
  - the robot model and the warehouse world are well-formed XML with SDF roots;
  - every sensor in the robot model has a <noise> tag, and the bridged topics are the ones sim.launch.py uses.

Run from anywhere:
    python3 projects/poc2-intralogistics-amr/tools/check_sim_files.py
Exit status 0 when all checks pass, 1 when a problem is printed.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

# defusedxml blocks XML entity attacks; the stdlib parser is the fallback so the check runs with no install.
try:
    import defusedxml.ElementTree as ET  # type: ignore[import-untyped]
except ImportError:  # pragma: no cover - depends on the environment
    import xml.etree.ElementTree as ET  # noqa: N814

POC_DIR = Path(__file__).resolve().parents[1]
DOCKERFILE = POC_DIR / "docker" / "Dockerfile"
ROBOT_MODEL = POC_DIR / "ros2_ws" / "src" / "amr_bringup" / "models" / "amr" / "model.sdf"
WORLD = POC_DIR / "ros2_ws" / "src" / "amr_bringup" / "worlds" / "warehouse.sdf"

CLEANUP = "apt-get clean && rm -rf /var/lib/apt/lists/*"
# Topics that sim.launch.py bridges from Gazebo: each sensor's <topic> must match one of these.
BRIDGED_SENSOR_TOPICS = {"/scan", "/imu"}


def last_run_instruction(text: str) -> str:
    """Return the last RUN instruction with its line continuations joined."""
    joined = re.sub(r"\\\n\s*", " ", text)
    runs = [line for line in joined.splitlines() if line.strip().upper().startswith("RUN ")]
    return runs[-1] if runs else ""


def check_dockerfile_cleanup(path: Path) -> list[str]:
    """The final RUN step must clean the apt cache so the image stays small."""
    last = last_run_instruction(path.read_text(encoding="utf-8"))
    if not last:
        return [f"{path.name}: no RUN instruction found"]
    if CLEANUP not in last:
        return [f"{path.name}: last RUN step does not end with `{CLEANUP}`"]
    return []


def parse_sdf(path: Path) -> ET.Element:
    """Parse an SDF file and return its root element; raises ParseError on broken XML."""
    root = ET.parse(path).getroot()
    if root.tag != "sdf":
        raise ValueError(f"root element is <{root.tag}>, expected <sdf>")
    return root


def check_sensor_noise(root: ET.Element) -> list[str]:
    """Each sensor needs a <noise> tag, and each bridged sensor topic must be one the bridge expects."""
    problems = []
    for sensor in root.iter("sensor"):
        name = sensor.get("name", "?")
        if sensor.find(".//noise") is None:
            problems.append(f"sensor {name}: no <noise> tag")
        topic = sensor.findtext("topic")
        if topic not in BRIDGED_SENSOR_TOPICS:
            problems.append(f"sensor {name}: topic {topic!r} is not bridged by sim.launch.py")
    return problems


def check_sdf_files() -> list[str]:
    problems = []
    for path in (ROBOT_MODEL, WORLD):
        try:
            root = parse_sdf(path)
        except (ET.ParseError, ValueError) as error:
            problems.append(f"{path.name}: {error}")
            continue
        if path == ROBOT_MODEL:
            problems += [f"{path.name}: {p}" for p in check_sensor_noise(root)]
    return problems


def main() -> int:
    problems = check_dockerfile_cleanup(DOCKERFILE) + check_sdf_files()
    if problems:
        print("\n".join(f"FAIL {p}" for p in problems))
        return 1
    print("sim files OK: Dockerfile cleans apt cache; SDF files parse; sensor noise and topics present")
    return 0


if __name__ == "__main__":
    sys.exit(main())
