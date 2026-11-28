"""Discrete-event fleet simulator for tote moves, and the search over robot counts.

What it models: orders arrive as a Poisson process, each order is one tote move from a pick
station to a dock, robots drive along the floor graph at a fixed speed, a stop costs a fixed
load/unload time, and robot availability is applied as a fraction of time.

What it does NOT model: traffic jams, aisle crossings, collisions, charging, breakdowns that
happen at random moments, or shelves. Two robots never block each other. The throughput and
utilisation are estimates from this simple model, not a promise about a real floor.

Units: lengths in metres, times in seconds inside this file (hours only where the name says
`_hours`). Money is never used here: the simulator never sees rupees (see SPEC.md).
"""

from __future__ import annotations

import heapq
import itertools
import random
import sys
from collections import deque
from pathlib import Path

_CONTRACTS = Path(__file__).resolve().parents[2] / "contracts"
if str(_CONTRACTS) not in sys.path:  # same as floor.py: works without another module importing first
    sys.path.insert(0, str(_CONTRACTS))

from p10_types import (  # noqa: E402
    Decisions,
    FloorGraph,
    NodeKind,
    SearchRow,
    SimResult,
    SiteProfile,
    Task,
)

_SECONDS_PER_HOUR = 3600.0


def make_tasks(graph: FloorGraph, site: SiteProfile, decisions: Decisions, seed: int) -> list[Task]:
    """Draw the order times, pick stations and docks for one run. Same seed, same list.

    Arrivals are a Poisson process with rate orders_per_hour / 3600 per second. The busiest
    hour (the hour centred on the middle of the run) runs at peak_factor times that rate. The
    code uses thinning: it draws candidate arrivals at the peak rate and keeps each one with
    probability rate(t) / peak rate.
    """
    picks = graph.nodes_of(NodeKind.PICK)
    docks = graph.nodes_of(NodeKind.DOCK)
    if not picks or not docks:
        raise ValueError("floor needs at least one pick station and one dock")
    if site.orders_per_hour <= 0:
        raise ValueError("orders_per_hour must be above zero")
    peak_factor = decisions.sim.peak_factor
    if peak_factor < 1.0:
        raise ValueError("sim.peak_factor must be 1.0 or more")

    horizon_s = decisions.sim.sim_hours * _SECONDS_PER_HOUR
    base_rate = site.orders_per_hour / _SECONDS_PER_HOUR  # orders per second
    peak_rate = base_rate * peak_factor
    peak_start = max(0.0, horizon_s / 2 - _SECONDS_PER_HOUR / 2)
    peak_end = min(horizon_s, horizon_s / 2 + _SECONDS_PER_HOUR / 2)

    rng = random.Random(seed)
    tasks: list[Task] = []
    now = 0.0
    while True:
        now += rng.expovariate(peak_rate)  # gap to the next candidate arrival
        if now >= horizon_s:
            break
        rate_now = peak_rate if peak_start <= now < peak_end else base_rate
        if rng.random() < rate_now / peak_rate:  # thinning: keep the arrival
            pick = rng.choice(picks)
            dock = rng.choice(docks)
            tasks.append(
                Task(task_id=len(tasks) + 1, release_s=now, pick_node_id=pick.id, dock_node_id=dock.id)
            )
    return tasks


def _adjacency(graph: FloorGraph) -> dict[str, list[tuple[str, float]]]:
    adj: dict[str, list[tuple[str, float]]] = {node.id: [] for node in graph.nodes}
    for edge in graph.edges:
        adj[edge.from_id].append((edge.to_id, edge.length_m))
    return adj


def _dijkstra(adj: dict[str, list[tuple[str, float]]], source: str) -> dict[str, float]:
    """Shortest drive distance in metres from source to every reachable node (Dijkstra)."""
    best: dict[str, float] = {source: 0.0}
    queue: list[tuple[float, str]] = [(0.0, source)]
    while queue:
        dist_here, here = heapq.heappop(queue)
        if dist_here > best.get(here, float("inf")):
            continue  # a shorter route was already found
        for there, length in adj[here]:
            candidate = dist_here + length
            if candidate < best.get(there, float("inf")):
                best[there] = candidate
                heapq.heappush(queue, (candidate, there))
    return best


class _Distances:
    """Caches one Dijkstra run per start node so each pair is looked up once."""

    def __init__(self, graph: FloorGraph) -> None:
        self._adj = _adjacency(graph)
        self._from: dict[str, dict[str, float]] = {}

    def metres(self, start: str, end: str) -> float:
        if start not in self._from:
            self._from[start] = _dijkstra(self._adj, start)
        if end not in self._from[start]:
            raise ValueError(f"no drivable route from {start!r} to {end!r}; check the aisles")
        return self._from[start][end]


def _worst_single_task_s(distances: _Distances, graph: FloorGraph, decisions: Decisions) -> float:
    """Longest time one tote move can take from any dock with an idle robot.

    Used to stop counting orders that arrive too late to finish inside the run, so an order
    released at the very end is not called unserved only because the clock stopped.
    """
    rd = decisions.robot
    docks = graph.nodes_of(NodeKind.DOCK)
    picks = graph.nodes_of(NodeKind.PICK)
    worst_m = 0.0
    for start in docks:
        for pick in picks:
            for dock in docks:
                trip_m = distances.metres(start.id, pick.id) + distances.metres(pick.id, dock.id)
                worst_m = max(worst_m, trip_m)
    return worst_m / rd.speed_m_per_s / rd.availability + 2 * rd.load_unload_s / rd.availability


def run_fleet(graph: FloorGraph, tasks: list[Task], robots: int, decisions: Decisions) -> SimResult:
    """Play the tasks with a fixed number of robots and return the summary.

    Event loop: two kinds of event sit in a heap ordered by time. A "release" puts a task at
    the back of one first-come queue. A "finish" frees a robot after it delivers a tote. After
    each event, every idle robot takes the task at the front of the queue (lowest robot number
    first). A robot's trip for one task is: drive from where it is to the pick station, then to
    the dock, with one load stop and one unload stop. Each robot starts at the first dock.

    Availability is applied as time: each trip takes (drive time + stop time) / availability.

    Counting: orders released from warmup_hours up to the counted end are counted. The counted
    end is sim_hours minus the worst single-task time (see _worst_single_task_s). An order is
    done when it is delivered by sim_hours. Busy time and throughput are measured over the
    counted window only.
    """
    if robots < 1:
        raise ValueError("robots must be at least 1")
    sim = decisions.sim
    rd = decisions.robot
    distances = _Distances(graph)

    sim_end_s = sim.sim_hours * _SECONDS_PER_HOUR
    warm_s = sim.warmup_hours * _SECONDS_PER_HOUR
    counted_end_s = sim_end_s - _worst_single_task_s(distances, graph, decisions)
    if counted_end_s <= warm_s:
        raise ValueError("the run is too short for its warm-up once the last-order allowance is taken")
    window_s = counted_end_s - warm_s

    docks = graph.nodes_of(NodeKind.DOCK)
    if not docks:
        raise ValueError("floor needs at least one dock")
    robot_at = [docks[0].id] * robots  # every robot starts at the first dock
    idle = list(range(robots))  # robot numbers ready for a task, lowest first

    events: list[tuple[float, int, str, object]] = []
    counter = itertools.count()
    for task in tasks:
        heapq.heappush(events, (task.release_s, next(counter), "release", task))

    waiting: deque[Task] = deque()
    busy_s = 0.0
    released_counted = 0
    done_counted = 0
    total_task_s = 0.0

    def busy_inside_window(start: float, finish: float) -> float:
        overlap_start = max(start, warm_s)
        overlap_end = min(finish, counted_end_s)
        return max(0.0, overlap_end - overlap_start)

    def dispatch(now: float) -> None:
        nonlocal busy_s
        while idle and waiting:
            robot = idle.pop(0)
            task = waiting.popleft()
            drive_m = (
                distances.metres(robot_at[robot], task.pick_node_id)
                + distances.metres(task.pick_node_id, task.dock_node_id)
            )
            trip_s = (drive_m / rd.speed_m_per_s + 2 * rd.load_unload_s) / rd.availability
            finish = now + trip_s
            busy_s += busy_inside_window(now, finish)
            robot_at[robot] = task.dock_node_id
            heapq.heappush(events, (finish, next(counter), "finish", (robot, task)))

    while events:
        now, _, kind, payload = heapq.heappop(events)
        if kind == "release":
            task = payload  # type: ignore[assignment]
            if warm_s <= task.release_s < counted_end_s:
                released_counted += 1
            waiting.append(task)
        else:
            robot, task = payload  # type: ignore[misc]
            idle.append(robot)
            idle.sort()
            if warm_s <= task.release_s < counted_end_s and now <= sim_end_s:
                done_counted += 1
                total_task_s += now - task.release_s
        dispatch(now)

    hours = window_s / _SECONDS_PER_HOUR
    return SimResult(
        robots=robots,
        sim_hours=sim.sim_hours,
        tasks_released=released_counted,
        tasks_done=done_counted,
        throughput_per_hour=done_counted / hours,
        utilisation_mean=min(1.0, busy_s / (robots * window_s)),
        mean_task_s=total_task_s / done_counted if done_counted else 0.0,
    )


def search(graph: FloorGraph, site: SiteProfile, decisions: Decisions) -> list[SearchRow]:
    """Try 1, 2, ... robots. Stop at the first count that serves every order and is at or under target.

    One task list (one seed) is used for every robot count, so the rows compare like with like.
    A row is marked meets_target when unserved == 0 and mean utilisation <= utilisation_target.
    If no count meets the target up to max_robots, every row is returned with meets_target False.
    """
    tasks = make_tasks(graph, site, decisions, decisions.sim.random_seed)
    rows: list[SearchRow] = []
    for robots in range(1, decisions.sim.max_robots + 1):
        result = run_fleet(graph, tasks, robots, decisions)
        meets = result.unserved == 0 and result.utilisation_mean <= decisions.sim.utilisation_target
        rows.append(
            SearchRow(
                robots=robots,
                throughput_per_hour=result.throughput_per_hour,
                utilisation_mean=result.utilisation_mean,
                unserved=result.unserved,
                meets_target=meets,
            )
        )
        if meets:
            break
    return rows


def explain_search(rows: list[SearchRow], target: float) -> str:
    """One plain sentence on why the search stopped where it did. Printed by the tests and the report."""
    if not rows:
        return "no fleet size was tried"
    last = rows[-1]
    if not last.meets_target:
        return (
            f"no fleet up to {last.robots} robots serves every order at or under "
            f"{target:.0%} utilisation; the last try left {last.unserved} order(s) unserved "
            f"at {last.utilisation_mean:.0%} utilisation"
        )
    if len(rows) == 1:
        return (
            f"{last.robots} robot serves every order at {last.utilisation_mean:.0%} utilisation, "
            f"at or under the {target:.0%} target"
        )
    before = rows[-2]
    return (
        f"{last.robots} robots is the fewest that serves every order at {last.utilisation_mean:.0%} "
        f"utilisation, at or under the {target:.0%} target; {before.robots} robots left "
        f"{before.unserved} order(s) unserved at {before.utilisation_mean:.0%} utilisation"
    )
