"""When each charging policy sends a robot to charge, and how far it charges."""
from __future__ import annotations

from contracts.types import Battery, PolicyParams, POLICIES


def charge_target(policy: str, params: PolicyParams) -> float:
    """State of charge a robot charges up to under this policy."""
    if policy == "threshold":
        return params.threshold_to_soc
    if policy == "opportunity":
        return params.opportunity_to_soc
    if policy == "scheduled":
        return params.scheduled_to_soc
    if policy == "none":
        return params.threshold_to_soc   # baseline only charges when critical, and then to a full level
    raise ValueError(f"unknown policy {policy!r}; expected one of {POLICIES}")


def window_open(t: float, params: PolicyParams) -> bool:
    """True while time t (seconds) falls inside one of the scheduled charging windows."""
    return any(start <= t < start + params.window_length_s for start in params.window_starts_s)


def wants_charge(
    policy: str,
    soc: float,
    has_pending_task: bool,
    t: float,
    battery: Battery,
    params: PolicyParams,
) -> bool:
    """Decide whether an idle robot should drive to a charger now.

    A critical battery always charges. Beyond that, each policy has one rule:
    threshold: below a fixed level; opportunity: below a level and no task is waiting;
    scheduled: below a level while a window is open; none: never (except critical).
    """
    if soc < battery.critical_soc:
        return True
    if policy == "threshold":
        return soc < params.threshold_below_soc
    if policy == "opportunity":
        return (not has_pending_task) and soc < params.opportunity_below_soc
    if policy == "scheduled":
        return window_open(t, params) and soc < params.scheduled_to_soc
    if policy == "none":
        return False
    raise ValueError(f"unknown policy {policy!r}; expected one of {POLICIES}")
