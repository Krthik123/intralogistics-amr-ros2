"""Sweeps every policy over charger counts and seeds, then recommends the smallest dock that meets the tolerance."""
from __future__ import annotations

from statistics import mean

from contracts.types import Battery, Dock, PolicyParams, Scenario, Workload
from charger_planner.sim import run_scenario

SWEPT_POLICIES = ("threshold", "opportunity", "scheduled")


def _battery(cfg: dict) -> Battery:
    return Battery(
        capacity_wh=float(cfg["battery.capacity_wh"]),
        drive_power_w=float(cfg["battery.drive_power_w"]),
        idle_power_w=float(cfg["battery.idle_power_w"]),
        start_soc=float(cfg["battery.start_soc"]),
        knee_soc=float(cfg["battery.knee_soc"]),
        taper_end_fraction=float(cfg["battery.taper_end_fraction"]),
        reserve_soc=float(cfg["battery.reserve_soc"]),
        critical_soc=float(cfg["battery.critical_soc"]),
    )


def _params(cfg: dict) -> PolicyParams:
    return PolicyParams(
        threshold_below_soc=float(cfg["policy.threshold_below_soc"]),
        threshold_to_soc=float(cfg["policy.threshold_to_soc"]),
        opportunity_below_soc=float(cfg["policy.opportunity_below_soc"]),
        opportunity_to_soc=float(cfg["policy.opportunity_to_soc"]),
        window_starts_s=tuple(float(x) for x in cfg["policy.scheduled_window_starts_s"]),
        window_length_s=float(cfg["policy.scheduled_window_length_s"]),
        scheduled_to_soc=float(cfg["policy.scheduled_to_soc"]),
    )


def _scenario(cfg: dict, policy: str, chargers: int, seed: int, infinite: bool = False) -> Scenario:
    dock = Dock(
        chargers=chargers,
        charger_power_w=float(cfg["dock.charger_power_w"]),
        trip_s=float(cfg["dock.trip_s"]),
    )
    workload = Workload(
        robots=int(cfg["fleet.robots"]),
        tasks_per_hour=float(cfg["workload.tasks_per_hour"]),
        mean_task_s=float(cfg["workload.mean_task_s"]),
        horizon_s=float(cfg["workload.horizon_s"]),
        seed=seed,
    )
    return Scenario(policy, _battery(cfg), dock, _params(cfg), workload, infinite_battery=infinite)


def _loss_pct(baseline: int, completed: int) -> float:
    """Percent of baseline tasks lost to charging. Zero when the baseline itself finished nothing."""
    if baseline <= 0:
        return 0.0
    return 100.0 * (baseline - completed) / baseline


def _is_number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def recorded_inputs(cfg: dict) -> dict:
    """Every numeric input, and every list of numbers (the scheduled window starts), as the result records them."""
    inputs: dict = {}
    for key, value in cfg.items():
        if _is_number(value):
            inputs[key] = float(value)
        elif isinstance(value, (list, tuple)) and all(_is_number(item) for item in value):
            inputs[key] = [float(item) for item in value]
    return inputs


def plan(cfg: dict) -> dict:
    """Run the sweep and return a dict that matches contracts/output.schema.json."""
    seeds = list(range(int(cfg["workload.replications"])))
    tolerance = float(cfg["planner.loss_tolerance_pct"])
    max_chargers = int(cfg["dock.max_chargers"])
    # The baseline does not depend on charger count: batteries never run out.
    baseline_runs = [run_scenario(_scenario(cfg, "none", 1, s, infinite=True)) for s in seeds]
    baseline = [r.completed for r in baseline_runs]
    baseline_mean = mean(baseline)

    curves = []
    for policy in SWEPT_POLICIES:
        for chargers in range(1, max_chargers + 1):
            runs = [run_scenario(_scenario(cfg, policy, chargers, s)) for s in seeds]
            losses = [_loss_pct(b, r.completed) for b, r in zip(baseline, runs)]
            horizon = float(cfg["workload.horizon_s"])
            curves.append({
                "policy": policy,
                "chargers": chargers,
                "throughput_loss_pct_mean": mean(losses),
                "throughput_loss_pct_min": min(losses),
                "throughput_loss_pct_max": max(losses),
                "charger_utilisation_mean": mean(r.charger_busy_s / (chargers * horizon) for r in runs),
                "mean_queue_wait_s": mean(
                    r.queue_wait_total_s / r.charges_started if r.charges_started else 0.0 for r in runs
                ),
                "min_soc_mean": mean(r.min_soc for r in runs),
                "depleted_robot_s_mean": mean(r.depleted_robot_s for r in runs),
                "charges_per_run_mean": mean(r.charges_started for r in runs),
            })

    per_policy = []
    for policy in SWEPT_POLICIES:
        rows = [c for c in curves if c["policy"] == policy]
        met = [c for c in rows if c["throughput_loss_pct_mean"] <= tolerance]
        best = min(met, key=lambda c: c["chargers"]) if met else None
        per_policy.append({
            "policy": policy,
            "min_chargers": best["chargers"] if best else None,
            "throughput_loss_pct_mean": best["throughput_loss_pct_mean"] if best else None,
        })

    candidates = [p for p in per_policy if p["min_chargers"] is not None]
    if candidates:
        pick = min(candidates, key=lambda p: (p["min_chargers"], p["throughput_loss_pct_mean"]))
        met = True
    else:
        # Nothing meets the tolerance: report the lowest loss any tested row reached, honestly flagged.
        # Every row counts, not only max_chargers: loss is not always lower with one more charger.
        lowest = min(curves, key=lambda c: (c["throughput_loss_pct_mean"], c["chargers"]))
        pick = {"policy": lowest["policy"], "min_chargers": lowest["chargers"],
                "throughput_loss_pct_mean": lowest["throughput_loss_pct_mean"]}
        met = False

    notes = [
        "Synthetic arrivals: tasks come from a seeded random generator, not from a warehouse log.",
        "Battery and charger values are user inputs or assumptions listed in contracts/decisions.yaml.",
        "Baseline: the same tasks with batteries that never run out.",
    ]
    if not met:
        notes.append("No tested charger count meets the tolerance; the recommendation is the lowest loss reached.")

    return {
        "schema_version": "1.0",
        "inputs": recorded_inputs(cfg),
        "baseline_completed_mean": baseline_mean,
        "curves": curves,
        "recommendation": {
            "met": met,
            "policy": pick["policy"],
            "chargers": pick["min_chargers"],
            "throughput_loss_pct_mean": pick["throughput_loss_pct_mean"],
            "tolerance_pct": tolerance,
            "per_policy": per_policy,
        },
        "notes": notes,
    }
