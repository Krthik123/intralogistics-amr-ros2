"""Battery maths: how much energy a task and a drain take, and how long a charge takes."""
from __future__ import annotations

import math


def task_energy_wh(drive_power_w: float, duration_s: float) -> float:
    """Energy one task uses: power times time, converted from watt-seconds to watt-hours."""
    return drive_power_w * duration_s / 3600.0


def idle_drain_wh(idle_power_w: float, duration_s: float) -> float:
    """Energy lost while idle or travelling for a stretch of time."""
    return idle_power_w * duration_s / 3600.0


def charge_time_s(
    soc_from: float,
    soc_to: float,
    capacity_wh: float,
    charger_power_w: float,
    knee_soc: float = 0.8,
    taper_end_fraction: float = 0.1,
) -> float:
    """Seconds to charge from soc_from to soc_to with a constant-power phase then a linear taper.

    Below the knee the charger delivers full power P, so time = energy / P.
    Above the knee the power falls in a straight line, f(s) = 1 - m (s - knee) times P, with
    m chosen so that f(1) equals taper_end_fraction. Integrating dt = capacity ds / (P f(s))
    gives a logarithm, so the taper phase is exact, not a step simulation.
    """
    if soc_to <= soc_from:
        return 0.0
    if charger_power_w <= 0:
        raise ValueError("charger_power_w must be positive")
    if not 0 < knee_soc < 1:
        raise ValueError("knee_soc must be between 0 and 1 (exclusive)")
    hours = 0.0
    s = soc_from
    if s < knee_soc:
        upper = min(soc_to, knee_soc)
        hours += (upper - s) * capacity_wh / charger_power_w
        s = upper
    if s < soc_to:
        slope = (1.0 - taper_end_fraction) / (1.0 - knee_soc)

        def power_fraction(x: float) -> float:
            return 1.0 - slope * (x - knee_soc)

        hours += capacity_wh / charger_power_w * (
            math.log(power_fraction(s)) - math.log(power_fraction(soc_to))
        ) / slope
    return hours * 3600.0
