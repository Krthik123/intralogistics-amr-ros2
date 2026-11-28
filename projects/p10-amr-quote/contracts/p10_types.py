"""Shared types and file formats for the P10 AMR quote product.

Owned by the lead. The three build cards (P10-C1, P10-C2, P10-C3) import from here and never
change it. A change here is a contract change: the lead updates it and every card reads it again.

Parts and their files:
- floor file (JSON, input): see FLOOR_FILE_FORMAT below. Read by C1.
- decisions file (YAML, input): contracts/decisions.yaml. Read by load_decisions here.
- floor graph (in memory): FloorGraph. Built by C1, used by C2 and C3.
- fleet simulator result: SimResult. Produced by C2, used by C3.
- quote report (JSON, output): contracts/report.schema.json. Written by C3.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any

import yaml

FLOOR_FILE_FORMAT = """
Floor file (JSON). All lengths in metres, all times in hours unless the key says otherwise.
{
  "name": "text",
  "size_m": [width, height],
  "aisles": [{"id": "A1", "from": [x, y], "to": [x, y]}],        # straight two-way aisle
  "pick_stations": [{"id": "P1", "at": [x, y]}],                  # where a tote is picked
  "docks": [{"id": "D1", "at": [x, y]}],                          # where a tote leaves the site
  "chargers": [{"id": "C1", "at": [x, y]}],                       # optional
  "shelves": [{"at": [x, y], "size_m": [w, h]}],                  # optional obstacles
  "orders_per_hour": 120,                                          # average orders per hour
  "shift_hours_per_day": 8,
  "shifts_per_day": 2,
  "working_days_per_year": 300
}
"""


class NodeKind(str, Enum):
    AISLE = "aisle"
    PICK = "pick"
    DOCK = "dock"
    CHARGER = "charger"


@dataclass(frozen=True)
class Node:
    """A point the robot can stop at or pass through. x and y are metres from the south-west corner."""

    id: str
    kind: NodeKind
    x_m: float
    y_m: float


@dataclass(frozen=True)
class Edge:
    """A one-way drivable link. A two-way aisle is two Edge objects, one each way."""

    from_id: str
    to_id: str
    length_m: float


@dataclass(frozen=True)
class Box:
    """An axis-aligned rectangle obstacle. x_m and y_m are the centre, w_m and h_m the size, in metres."""

    x_m: float
    y_m: float
    w_m: float
    h_m: float


@dataclass
class FloorGraph:
    """The floor as a graph: nodes the robot stops at, edges it drives along, and obstacles."""

    name: str
    width_m: float
    height_m: float
    nodes: list[Node]
    edges: list[Edge]
    obstacles: list[Box] = field(default_factory=list)

    def node(self, node_id: str) -> Node:
        for candidate in self.nodes:
            if candidate.id == node_id:
                return candidate
        raise KeyError(f"no node named {node_id!r} in floor {self.name!r}")

    def nodes_of(self, kind: NodeKind) -> list[Node]:
        return [n for n in self.nodes if n.kind == kind]


@dataclass(frozen=True)
class SiteProfile:
    """How busy the site is. Taken from the floor file."""

    orders_per_hour: float
    shift_hours_per_day: float
    shifts_per_day: int
    working_days_per_year: int


@dataclass(frozen=True)
class Task:
    """One tote move: picked at a pick station, delivered to a dock. One order is one task (a simplification)."""

    task_id: int
    release_s: float  # seconds from the start of the run when the task appears
    pick_node_id: str
    dock_node_id: str


@dataclass(frozen=True)
class SimResult:
    """Result of one fleet run with a fixed number of robots. Times in seconds unless the key says hours."""

    robots: int
    sim_hours: float
    tasks_released: int
    tasks_done: int
    throughput_per_hour: float  # tasks_done divided by the counted hours
    utilisation_mean: float  # fraction 0 to 1, mean share of counted time robots were busy
    mean_task_s: float  # release to delivery, averaged over finished tasks

    @property
    def unserved(self) -> int:
        return self.tasks_released - self.tasks_done


@dataclass(frozen=True)
class RobotDecisions:
    speed_m_per_s: float
    load_unload_s: float
    availability: float
    capex_per_amr_inr: float | None


@dataclass(frozen=True)
class LabourDecisions:
    operator_wage_inr_per_hour: float | None
    overhead_factor: float
    human_seconds_per_task: float


@dataclass(frozen=True)
class RunningDecisions:
    service_pct_of_capex_per_year: float


@dataclass(frozen=True)
class SimDecisions:
    sim_hours: float
    warmup_hours: float
    peak_factor: float
    random_seed: int
    max_robots: int
    utilisation_target: float


@dataclass(frozen=True)
class Decisions:
    currency: str
    robot: RobotDecisions
    labour: LabourDecisions
    running: RunningDecisions
    sim: SimDecisions

    def missing_for_quote(self) -> list[str]:
        """Names of the rupee values that are still null. A quote needs all of them."""
        missing = []
        if self.robot.capex_per_amr_inr is None:
            missing.append("robot.capex_per_amr_inr")
        if self.labour.operator_wage_inr_per_hour is None:
            missing.append("labour.operator_wage_inr_per_hour")
        return missing


class DecisionsError(ValueError):
    """Raised when decisions.yaml has a missing key, a wrong unit or an out-of-range value."""


def _fraction(name: str, value: Any) -> float:
    if not isinstance(value, (int, float)) or not 0.0 <= float(value) <= 1.0:
        raise DecisionsError(f"{name} must be a fraction from 0 to 1, got {value!r}")
    return float(value)


def _optional_rupees(name: str, value: Any) -> float | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
        raise DecisionsError(f"{name} must be rupees (0 or more) or null, got {value!r}")
    return float(value)


def load_decisions(path: Path) -> Decisions:
    """Read decisions.yaml and check every value. Nulls are allowed here; quote() refuses them later."""
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise DecisionsError("decisions file must be a YAML mapping")
    if raw.get("currency") != "INR":
        raise DecisionsError("currency must be INR")
    try:
        robot, labour = raw["robot"], raw["labour"]
        running, sim = raw["running"], raw["sim"]
        decisions = Decisions(
            currency="INR",
            robot=RobotDecisions(
                speed_m_per_s=float(robot["speed_m_per_s"]),
                load_unload_s=float(robot["load_unload_s"]),
                availability=_fraction("robot.availability", robot["availability"]),
                capex_per_amr_inr=_optional_rupees("robot.capex_per_amr_inr", robot["capex_per_amr_inr"]),
            ),
            labour=LabourDecisions(
                operator_wage_inr_per_hour=_optional_rupees(
                    "labour.operator_wage_inr_per_hour", labour["operator_wage_inr_per_hour"]
                ),
                overhead_factor=float(labour["overhead_factor"]),
                human_seconds_per_task=float(labour["human_seconds_per_task"]),
            ),
            running=RunningDecisions(
                service_pct_of_capex_per_year=_fraction(
                    "running.service_pct_of_capex_per_year", running["service_pct_of_capex_per_year"]
                ),
            ),
            sim=SimDecisions(
                sim_hours=float(sim["sim_hours"]),
                warmup_hours=float(sim["warmup_hours"]),
                peak_factor=float(sim["peak_factor"]),
                random_seed=int(sim["random_seed"]),
                max_robots=int(sim["max_robots"]),
                utilisation_target=_fraction("sim.utilisation_target", sim["utilisation_target"]),
            ),
        )
    except KeyError as missing:
        raise DecisionsError(f"decisions file is missing key {missing}") from missing
    if decisions.labour.overhead_factor < 1.0:
        raise DecisionsError("labour.overhead_factor must be 1.0 or more")
    if decisions.sim.warmup_hours < 0:
        raise DecisionsError("sim.warmup_hours must be 0 or more")
    if not decisions.sim.peak_factor >= 1.0:
        raise DecisionsError("sim.peak_factor must be 1 or more")
    if decisions.sim.warmup_hours >= decisions.sim.sim_hours:
        raise DecisionsError("sim.warmup_hours must be less than sim.sim_hours")
    if decisions.sim.max_robots < 1:
        raise DecisionsError("sim.max_robots must be at least 1")
    return decisions


@dataclass(frozen=True)
class SearchRow:
    """One fleet size tried by the search, with its simulator result summarised for the report."""

    robots: int
    throughput_per_hour: float
    utilisation_mean: float
    unserved: int
    meets_target: bool


@dataclass(frozen=True)
class CostResult:
    """Rupee figures for the recommended fleet. Every figure is in INR."""

    robots: int
    capex_total_inr: float
    labour_saving_inr_per_year: float
    running_cost_inr_per_year: float
    net_saving_inr_per_year: float
    payback_months: float | None  # None when net saving is zero or negative


@dataclass(frozen=True)
class Report:
    """The quote. C3 writes it to JSON that matches contracts/report.schema.json."""

    schema_version: str
    site_name: str
    site: SiteProfile
    search: list[SearchRow]
    recommended_robots: int | None
    cost: CostResult | None
    assumptions: list[str]
    not_real: list[str]
    generated_by: str = "p10-amr-quote"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
