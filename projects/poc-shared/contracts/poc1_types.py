"""Shared names, sizes and types for POC1 (OmniSort-VLA).

Every POC1 module imports its names from here, so two coders cannot pick
different words for the same thing ("top" vs "overhead", joint order).
Nothing in this file runs the simulator or a model. It only fixes the
names, sizes and checks that the modules agree on.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

# --- Observation and action keys (flat, LeRobot-style names) ----------------
OBS_STATE = "observation.state"  # 6 joint angles, radians, in JOINT_ORDER
OBS_IMAGE_OVERHEAD = "observation.images.overhead"
OBS_IMAGE_WRIST = "observation.images.wrist"
ACTION = "action"  # 6 joint targets, radians, in JOINT_ORDER
TASK = "task"  # the order text for the episode

OBSERVATION_KEYS = (OBS_STATE, OBS_IMAGE_OVERHEAD, OBS_IMAGE_WRIST)

# --- Cameras, images, control rate ------------------------------------------
CAMERA_NAMES = ("overhead", "wrist")
IMAGE_HEIGHT_PX = 240
IMAGE_WIDTH_PX = 320
IMAGE_CHANNELS = 3  # RGB, uint8
CONTROL_HZ = 30  # policy and dataset frame rate, frames per second

# --- SO-101 arm --------------------------------------------------------------
JOINT_ORDER = (
    "shoulder_pan",
    "shoulder_lift",
    "elbow_flex",
    "wrist_flex",
    "wrist_roll",
    "gripper",
)  # every value is in radians

# --- Parts, trays and the reject bin ----------------------------------------
PART_TYPES = ("red", "blue", "damaged")  # two colours and one damaged variant
TRAY_A = "tray_a"
TRAY_B = "tray_b"
REJECT_BIN = "reject"
TRAY_NAMES = (TRAY_A, TRAY_B)
DESTINATIONS = TRAY_NAMES + (REJECT_BIN,)


def part_id(part_type: str, index: int) -> str:
    """Return the instance name of a part, for example red_1."""
    if part_type not in PART_TYPES:
        raise ValueError(f"unknown part type: {part_type!r}")
    if index < 1:
        raise ValueError(f"part index starts at 1, got {index}")
    return f"{part_type}_{index}"


def is_part_id(name: str) -> bool:
    """True for names such as red_1 or damaged_2."""
    stem, sep, number = name.rpartition("_")
    return bool(sep) and stem in PART_TYPES and number.isdigit() and int(number) >= 1


@dataclass(frozen=True)
class SubTask:
    """One pick-and-place step that the planner asks the policy to run."""

    pick: str  # a part id, for example "red_1"
    place: str  # a destination: tray_a, tray_b or reject

    def __post_init__(self) -> None:
        if not is_part_id(self.pick):
            raise ValueError(f"unknown part id: {self.pick!r}")
        if self.place not in DESTINATIONS:
            raise ValueError(f"unknown destination: {self.place!r}")

    def to_json(self) -> dict[str, str]:
        return {"pick": self.pick, "place": self.place}

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> "SubTask":
        return cls(pick=str(data["pick"]), place=str(data["place"]))


@dataclass(frozen=True)
class EvalMetrics:
    """The numbers printed after an eval run and published to dashboard/metrics."""

    trials: int
    plan_success_rate: float  # 0 to 1: the planner gave a valid, correct plan
    execution_success_rate: float  # 0 to 1: the arm put every part in its place
    picks_per_hour: float
    control_hz: float  # measured control loop rate, Hz
    interventions: int  # times a person or the checker had to step in
    mean_seconds_between_interventions: float | None  # None when there were none

    def __post_init__(self) -> None:
        if self.trials < 1:
            raise ValueError("trials must be at least 1")
        for name in ("plan_success_rate", "execution_success_rate"):
            value = getattr(self, name)
            if not 0.0 <= value <= 1.0:
                raise ValueError(f"{name} must be between 0 and 1, got {value}")
        if self.interventions < 0:
            raise ValueError("interventions cannot be negative")
        if self.control_hz < 0 or self.picks_per_hour < 0:
            raise ValueError("rates cannot be negative")

    def to_json(self) -> dict[str, Any]:
        return asdict(self)
