"""Tests for the fleet simulator: task making, exact travel time, determinism, search.

Run from the repo root:
    python3 -m pytest projects/p10-amr-quote/tests/test_fleet_sim.py -q

The floor is built by hand here (a straight line of two-way aisles), so these tests do not
depend on the floor-file loader.
"""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "contracts"))

from p10 import fleet_sim as fs  # noqa: E402
from p10_types import (  # noqa: E402
    Decisions,
    Edge,
    FloorGraph,
    LabourDecisions,
    Node,
    NodeKind,
    RobotDecisions,
    RunningDecisions,
    SimDecisions,
    SiteProfile,
    Task,
)


def make_decisions(
    speed: float = 1.0,
    load_unload: float = 5.0,
    availability: float = 1.0,
    sim_hours: float = 1.0,
    warmup_hours: float = 0.0,
    peak_factor: float = 1.0,
    seed: int = 1,
    max_robots: int = 10,
    target: float = 0.8,
) -> Decisions:
    """Decisions with every tunable set by the test. Rupee values are null: the simulator never reads them."""
    return Decisions(
        currency="INR",
        robot=RobotDecisions(
            speed_m_per_s=speed,
            load_unload_s=load_unload,
            availability=availability,
            capex_per_amr_inr=None,
        ),
        labour=LabourDecisions(
            operator_wage_inr_per_hour=None,
            overhead_factor=1.3,
            human_seconds_per_task=90.0,
        ),
        running=RunningDecisions(service_pct_of_capex_per_year=0.08),
        sim=SimDecisions(
            sim_hours=sim_hours,
            warmup_hours=warmup_hours,
            peak_factor=peak_factor,
            random_seed=seed,
            max_robots=max_robots,
            utilisation_target=target,
        ),
    )


def line_floor() -> FloorGraph:
    """Docks D1 (0 m) and D2 (30 m), pick stations P1 (10 m) and P2 (20 m), two-way aisles 10 m apart.

    Positions are on one line, so every shortest path is the sum of the aisle lengths between the nodes.
    """
    nodes = [
        Node("D1", NodeKind.DOCK, 0.0, 0.0),
        Node("P1", NodeKind.PICK, 10.0, 0.0),
        Node("P2", NodeKind.PICK, 20.0, 0.0),
        Node("D2", NodeKind.DOCK, 30.0, 0.0),
    ]
    pairs = [("D1", "P1"), ("P1", "P2"), ("P2", "D2")]
    edges = []
    for a, b in pairs:
        edges.append(Edge(a, b, 10.0))
        edges.append(Edge(b, a, 10.0))
    return FloorGraph(name="line", width_m=30.0, height_m=1.0, nodes=nodes, edges=edges)


def test_light_load_one_robot_utilisation_under_one() -> None:
    graph = line_floor()
    decisions = make_decisions(speed=1.2, load_unload=20.0, sim_hours=2.0, warmup_hours=0.1)
    site = SiteProfile(orders_per_hour=20, shift_hours_per_day=8, shifts_per_day=2, working_days_per_year=300)
    tasks = fs.make_tasks(graph, site, decisions, seed=3)
    result = fs.run_fleet(graph, tasks, robots=1, decisions=decisions)
    assert result.utilisation_mean < 1.0
    assert result.unserved == 0


def test_same_seed_gives_same_tasks_and_same_result() -> None:
    graph = line_floor()
    decisions = make_decisions(sim_hours=2.0, warmup_hours=0.1, peak_factor=1.5)
    site = SiteProfile(orders_per_hour=120, shift_hours_per_day=8, shifts_per_day=2, working_days_per_year=300)
    first = fs.make_tasks(graph, site, decisions, seed=7)
    second = fs.make_tasks(graph, site, decisions, seed=7)
    assert first == second
    other = fs.make_tasks(graph, site, decisions, seed=8)
    assert first != other
    assert fs.run_fleet(graph, first, 2, decisions) == fs.run_fleet(graph, second, 2, decisions)


def test_task_release_times_are_sorted_inside_the_run() -> None:
    graph = line_floor()
    decisions = make_decisions(sim_hours=3.0, peak_factor=2.0)
    site = SiteProfile(orders_per_hour=60, shift_hours_per_day=8, shifts_per_day=1, working_days_per_year=300)
    tasks = fs.make_tasks(graph, site, decisions, seed=2)
    releases = [t.release_s for t in tasks]
    assert releases == sorted(releases)
    assert all(0.0 <= r < 3.0 * 3600.0 for r in releases)
    assert {t.pick_node_id for t in tasks} <= {"P1", "P2"}
    assert {t.dock_node_id for t in tasks} <= {"D1", "D2"}


def test_more_robots_never_give_lower_throughput() -> None:
    graph = line_floor()
    decisions = make_decisions(speed=1.2, load_unload=20.0, sim_hours=3.0, warmup_hours=0.2)
    site = SiteProfile(orders_per_hour=300, shift_hours_per_day=8, shifts_per_day=1, working_days_per_year=300)
    for seed in (1, 2, 3):
        tasks = fs.make_tasks(graph, site, decisions, seed=seed)
        throughputs = [fs.run_fleet(graph, tasks, n, decisions).throughput_per_hour for n in range(1, 6)]
        assert throughputs == sorted(throughputs), f"seed {seed}: {throughputs}"


def test_exact_travel_time_on_known_distances() -> None:
    """One task, one robot starting at D1: drive D1->P1 (10 m) then P1->D2 (20 m) = 30 m at 1 m/s,
    plus two stops of 5 s each, so the trip is 30 + 10 = 40 s with availability 1.0."""
    graph = line_floor()
    decisions = make_decisions(speed=1.0, load_unload=5.0, availability=1.0, sim_hours=1.0, warmup_hours=0.0)
    task = Task(task_id=1, release_s=0.0, pick_node_id="P1", dock_node_id="D2")
    result = fs.run_fleet(graph, [task], robots=1, decisions=decisions)
    assert result.tasks_done == 1
    assert result.mean_task_s == 40.0


def test_availability_stretches_the_same_trip() -> None:
    graph = line_floor()
    decisions = make_decisions(speed=1.0, load_unload=5.0, availability=0.5, sim_hours=1.0, warmup_hours=0.0)
    task = Task(task_id=1, release_s=0.0, pick_node_id="P1", dock_node_id="D2")
    result = fs.run_fleet(graph, [task], robots=1, decisions=decisions)
    assert result.mean_task_s == 80.0


def test_search_on_two_station_floor_returns_a_fleet_with_a_reason() -> None:
    graph = line_floor()
    decisions = make_decisions(
        speed=1.2, load_unload=20.0, sim_hours=8.0, warmup_hours=0.5, peak_factor=1.5, seed=1,
        max_robots=10, target=0.8,
    )
    site = SiteProfile(orders_per_hour=120, shift_hours_per_day=8, shifts_per_day=2, working_days_per_year=300)
    rows = fs.search(graph, site, decisions)
    reason = fs.explain_search(rows, decisions.sim.utilisation_target)
    print(f"\nP10-C2 search reason: {reason}")
    for row in rows:
        print(
            f"  robots={row.robots} throughput/h={row.throughput_per_hour:.1f} "
            f"util={row.utilisation_mean:.2f} unserved={row.unserved} meets={row.meets_target}"
        )
    assert rows, "search must try at least one fleet size"
    assert rows[-1].meets_target, reason
    assert all(not r.meets_target for r in rows[:-1])
    assert rows[-1].robots <= decisions.sim.max_robots
