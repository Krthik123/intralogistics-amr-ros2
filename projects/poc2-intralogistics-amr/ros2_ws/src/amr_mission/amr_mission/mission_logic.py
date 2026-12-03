"""Pure-Python mission state machine for POC2: pick-up -> drop-off -> dock, with retries.

Nothing in this file imports ROS, so the logic runs and is tested in plain Python.
mission.py sends each goal to Nav2, then feeds the result back into Mission.record().
The retry rule and every tunable number come from projects/poc-shared/contracts/decisions.yaml
and from config/mission.yaml, never from constants written here.
"""

from __future__ import annotations

import math
import os
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any

import yaml

GOAL_SEQUENCE: tuple[str, ...] = ("pick_up", "drop_off", "dock")
# A cycle that starts on the charger backs off it first. Live 2026-12-03: without it, cycle 2 failed 3/3 with
# START_OCCUPIED (205): parked 5 cm from the charger, Nav2's 0.57 m robot circle overlaps it, so no path can start.
UNDOCK_FIRST: tuple[str, ...] = ("undock", *GOAL_SEQUENCE)
RETRY_KEY = "p2_4_mission_retry_rule"  # decision P2-4 in contracts/decisions.yaml
AFTER_LAST_RETRY_CHOICES = ("abort_and_report", "skip_station")
DECISIONS_RELATIVE_PATH = Path("projects/poc-shared/contracts/decisions.yaml")
STATION_GOALS = ("pick_up", "drop_off")


class Outcome(str, Enum):
    """What Nav2 reported for one goal. Mirrors TaskResult in nav2_simple_commander."""

    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELED = "canceled"
    UNKNOWN = "unknown"


class Action(str, Enum):
    """What the mission decided after one result. The runner must carry it out."""

    NEXT = "next"  # goal succeeded: move to the next goal
    RETRY = "retry"  # goal failed and retries remain: send the same goal again
    SKIP = "skip"  # retries used up, rule is skip_station: move to the next goal
    ABORT = "abort"  # stop the mission and report it


@dataclass(frozen=True)
class MissionRules:
    """Decision P2-4, read from decisions.yaml."""

    max_retries: int  # retries of one goal after its first failure
    after_last_retry: str  # one of AFTER_LAST_RETRY_CHOICES

    def __post_init__(self) -> None:
        if self.max_retries < 0:
            raise ValueError(f"max_retries cannot be negative, got {self.max_retries}")
        if self.after_last_retry not in AFTER_LAST_RETRY_CHOICES:
            raise ValueError(
                f"after_last_retry must be one of {AFTER_LAST_RETRY_CHOICES}, got {self.after_last_retry!r}"
            )


@dataclass(frozen=True)
class Pose2D:
    """A place on the floor in the map frame: metres and radians."""

    x: float
    y: float
    yaw: float


@dataclass(frozen=True)
class MissionConfig:
    """Contents of config/mission.yaml."""

    dock_id: str  # a dock name listed in amr_bringup/config/docking.yaml
    cycles: int  # how many full runs one launch makes
    stations: dict[str, Pose2D]  # keys: pick_up, drop_off


@dataclass(frozen=True)
class MissionEvent:
    """One attempt at one goal, as the mission recorded it."""

    goal: str
    attempt: int  # 1 for the first try, 2 for the first retry, and so on
    outcome: Outcome
    error_code: int = 0  # Nav2 error code when the goal failed, 0 when none


@dataclass
class Mission:
    """The state machine. Each goal is tried, retried, skipped or aborts the mission."""

    rules: MissionRules
    goals: tuple[str, ...] = GOAL_SEQUENCE
    index: int = 0
    retries_used: int = 0  # retries already spent on the current goal
    state: str = "running"  # running, done or failed
    completed: list[str] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)
    events: list[MissionEvent] = field(default_factory=list)

    def __post_init__(self) -> None:
        # Q28 seeded probe: an empty goal list left the mission "running" with no goal, and current_goal raised
        # IndexError. A mission must have something to do.
        if not self.goals:
            raise ValueError("a mission needs at least one goal")

    @property
    def current_goal(self) -> str | None:
        """The goal to send to Nav2 now, or None when the mission has finished."""
        return self.goals[self.index] if self.state == "running" else None

    @property
    def attempt(self) -> int:
        """Attempt number of the current goal, counting from 1."""
        return self.retries_used + 1

    def record(self, outcome: Outcome, error_code: int = 0) -> Action:
        """Store one Nav2 result for the current goal and return what to do next."""
        if self.state != "running":
            raise RuntimeError(f"mission already {self.state}; there is no goal to record")
        goal = self.goals[self.index]
        self.events.append(MissionEvent(goal, self.attempt, outcome, error_code))

        if outcome is Outcome.SUCCEEDED:
            self.completed.append(goal)
            return self._move_on(Action.NEXT)
        if outcome is Outcome.CANCELED:
            # A cancel is an operator's decision, so it is never retried.
            return self._fail()
        # FAILED or UNKNOWN: use the retry rule.
        if self.retries_used < self.rules.max_retries:
            self.retries_used += 1
            return Action.RETRY
        if goal == "undock":  # never skipped: the next goal would start with the robot still on the charger
            return self._fail()
        if self.rules.after_last_retry == "skip_station":
            self.skipped.append(goal)
            return self._move_on(Action.SKIP)
        return self._fail()

    def _move_on(self, action: Action) -> Action:
        self.index += 1
        self.retries_used = 0
        if self.index == len(self.goals):
            self.state = "done"
        return action

    def _fail(self) -> Action:
        self.state = "failed"
        return Action.ABORT

    def report(self) -> dict[str, Any]:
        """Plain dict for the log: final state, goals done, skipped, every attempt, dock errors."""
        attempts = [_event_dict(event) for event in self.events]
        return {
            "state": self.state,
            "completed": list(self.completed),
            "skipped": list(self.skipped),
            "attempts": attempts,
            "dock_errors": [
                entry
                for entry, event in zip(attempts, self.events)
                if event.goal == "dock" and event.outcome is not Outcome.SUCCEEDED
            ],
        }


def _event_dict(event: MissionEvent) -> dict[str, Any]:
    return {
        "goal": event.goal,
        "attempt": event.attempt,
        "outcome": event.outcome.value,
        "error_code": event.error_code,
    }


def load_mission_rules(decisions_path: Path) -> MissionRules:
    """Read decision P2-4 from contracts/decisions.yaml."""
    data = yaml.safe_load(Path(decisions_path).read_text(encoding="utf-8"))
    rule = data[RETRY_KEY]
    return MissionRules(
        max_retries=int(rule["max_retries"]),
        after_last_retry=str(rule["after_last_retry"]),
    )


def find_decisions_file(start: Path | None = None) -> Path:
    """Find the shared decisions file.

    With no start folder, the POC_DECISIONS environment variable wins when set: docker-compose sets
    it to /contracts/decisions.yaml and mounts only ros2_ws, so an upward search cannot work there.
    Otherwise search upward from start (default: the current folder).
    """
    override = os.environ.get("POC_DECISIONS")
    if start is None and override:
        return Path(override)
    here = Path(start or Path.cwd()).resolve()
    for folder in (here, *here.parents):
        candidate = folder / DECISIONS_RELATIVE_PATH
        if candidate.is_file():
            return candidate
    raise FileNotFoundError(
        f"{DECISIONS_RELATIVE_PATH} not found above {here}; pass the decisions_file parameter or set POC_DECISIONS"
    )


def load_mission_config(config_path: Path) -> MissionConfig:
    """Read config/mission.yaml and check that the stations and cycle count make sense."""
    data = yaml.safe_load(Path(config_path).read_text(encoding="utf-8"))
    stations = {
        name: Pose2D(float(place["x"]), float(place["y"]), float(place["yaw"]))
        for name, place in data["stations"].items()
    }
    # Q28 seeded probe: float(".nan") and float(".inf") were accepted, and Nav2 would get a NaN goal pose.
    bad = [name for name, pose in stations.items() if not all(map(math.isfinite, (pose.x, pose.y, pose.yaw)))]
    if bad:
        raise ValueError(f"mission.yaml station(s) {bad} need finite x, y and yaw")
    missing = [goal for goal in STATION_GOALS if goal not in stations]
    if missing:
        raise ValueError(f"mission.yaml is missing station(s): {missing}")
    cycles = int(data["cycles"])
    if cycles < 1:
        raise ValueError(f"cycles must be at least 1, got {cycles}")
    return MissionConfig(dock_id=str(data["dock_id"]), cycles=cycles, stations=stations)


def load_dock_type(docking_path: Path, dock_id: str) -> str:
    """Return the dock plugin type of a dock (what UndockRobot asks for), from amr_bringup/config/docking.yaml."""
    params = yaml.safe_load(Path(docking_path).read_text(encoding="utf-8"))["docking_server"]["ros__parameters"]
    if dock_id not in params.get("docks", []):
        raise ValueError(f"dock {dock_id!r} is not listed under docks in {docking_path}")
    return str(params[dock_id]["type"])


def load_dock_xy(docking_path: Path, dock_id: str) -> tuple[float, float]:
    """Return the x and y of a dock in the map frame, from amr_bringup/config/docking.yaml."""
    data = yaml.safe_load(Path(docking_path).read_text(encoding="utf-8"))
    params = data["docking_server"]["ros__parameters"]
    if dock_id not in params.get("docks", []):
        raise ValueError(f"dock {dock_id!r} is not listed under docks in {docking_path}")
    x, y, _yaw = params[dock_id]["pose"]
    return float(x), float(y)


def yaw_to_quaternion(yaw: float) -> tuple[float, float]:
    """Return (z, w) of a quaternion that turns the robot by yaw about the vertical axis."""
    return math.sin(yaw / 2.0), math.cos(yaw / 2.0)


def pose_error_m(x: float, y: float, target_x: float, target_y: float) -> float:
    """Straight-line distance in metres between the robot and the target point."""
    return math.hypot(x - target_x, y - target_y)
