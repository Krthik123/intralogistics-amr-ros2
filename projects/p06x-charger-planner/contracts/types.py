"""Typed inputs and results for the charger planner. Units are in each field name."""
from __future__ import annotations

from dataclasses import dataclass

# "none" is the baseline: robots never need to charge (infinite battery) or only charge when critical.
POLICIES = ("threshold", "opportunity", "scheduled", "none")


@dataclass(frozen=True)
class Battery:
    capacity_wh: float          # usable energy of one robot battery, watt-hours
    drive_power_w: float        # average draw while doing a task, watts
    idle_power_w: float         # draw while idle, travelling to or waiting at a charger, watts
    start_soc: float            # state of charge at shift start, fraction 0..1
    knee_soc: float             # state of charge where charging slows down, fraction 0..1
    taper_end_fraction: float   # charge power at 100 % as a fraction of charger power, 0..1
    reserve_soc: float          # a robot must keep this much charge after taking a task, fraction
    critical_soc: float         # a robot below this charges now, whatever the policy, fraction


@dataclass(frozen=True)
class Dock:
    chargers: int               # number of chargers in the dock, count
    charger_power_w: float      # power each charger delivers, watts
    trip_s: float               # travel time from the work area to a charger, seconds, one way


@dataclass(frozen=True)
class PolicyParams:
    threshold_below_soc: float          # threshold policy: charge when below this, fraction
    threshold_to_soc: float             # threshold policy: charge up to this, fraction
    opportunity_below_soc: float        # opportunity policy: charge when idle and below this, fraction
    opportunity_to_soc: float           # opportunity policy: charge up to this, fraction
    window_starts_s: tuple[float, ...]  # scheduled policy: window start times, seconds from shift start
    window_length_s: float              # scheduled policy: how long each window stays open, seconds
    scheduled_to_soc: float             # scheduled policy: charge up to this inside a window, fraction


@dataclass(frozen=True)
class Workload:
    robots: int                 # number of robots in the fleet, count
    tasks_per_hour: float       # mean task arrival rate, tasks per hour (Poisson arrivals)
    mean_task_s: float          # mean task duration, seconds (exponential)
    horizon_s: float            # simulated shift length, seconds
    seed: int                   # random seed; the same seed gives the same tasks for every policy


@dataclass(frozen=True)
class Scenario:
    policy: str                 # one of POLICIES
    battery: Battery
    dock: Dock
    params: PolicyParams
    workload: Workload
    infinite_battery: bool = False   # True only for the baseline run


@dataclass(frozen=True)
class RunResult:
    policy: str
    chargers: int
    seed: int
    arrivals: int               # tasks that arrived within the horizon, count
    completed: int              # tasks finished within the horizon, count
    charges_started: int        # charge sessions started, count
    charger_busy_s: float       # charger-seconds in use within the horizon, seconds
    queue_wait_total_s: float   # total time robots waited for a free charger, seconds
    max_queue: int              # longest line of robots waiting for a charger, count
    min_soc: float              # lowest state of charge any robot reached, fraction
    depleted_robot_s: float     # robot-seconds spent at 0 % charge (upper bound by linear drain), seconds
    unservable_tasks: int = 0   # tasks longer than a full charge can carry, dropped (counted as lost), count
