"""Discrete-event simulation of robots, tasks, a charger queue and one charging policy."""
from __future__ import annotations

import heapq
import random
from collections import deque
from itertools import count

from contracts.types import RunResult, Scenario, Workload
from charger_planner.battery import charge_time_s, idle_drain_wh, task_energy_wh
from charger_planner.policies import charge_target, wants_charge

# Robot states. Energy drains at idle power in every state except BUSY and CHARGING.
IDLE, BUSY, TO_CHARGER, QUEUED, CHARGING, RETURNING = (
    "idle", "busy", "to_charger", "queued", "charging", "returning",
)
DRAINING_STATES = (IDLE, TO_CHARGER, QUEUED, RETURNING)

# Event kinds, processed in time order from a heap.
ARRIVE, TASK_DONE, AT_CHARGER, CHARGE_DONE, BACK, KICK = range(6)


def make_tasks(workload: Workload) -> list[tuple[float, float]]:
    """Synthetic task list: (arrival time s, duration s). Poisson arrivals, exponential durations.

    The list depends only on the workload seed, so every policy sees the same tasks.
    """
    rng = random.Random(workload.seed)
    rate_per_s = workload.tasks_per_hour / 3600.0
    tasks: list[tuple[float, float]] = []
    if rate_per_s <= 0:
        return tasks
    t = 0.0
    while True:
        t += rng.expovariate(rate_per_s)
        if t > workload.horizon_s:
            break
        tasks.append((t, rng.expovariate(1.0 / workload.mean_task_s)))
    return tasks


class _Robot:
    def __init__(self, robot_id: int, energy_wh: float) -> None:
        self.id = robot_id
        self.energy_wh = energy_wh
        self.min_energy_wh = energy_wh
        self.state = IDLE
        self.last_t = 0.0
        self.target_soc = 0.0
        self.queued_at = 0.0


class _Sim:
    def __init__(self, scenario: Scenario) -> None:
        self.scn = scenario
        self.b = scenario.battery
        self.d = scenario.dock
        self.p = scenario.params
        self.w = scenario.workload
        self.inf = scenario.infinite_battery
        self.cap = self.b.capacity_wh
        start_wh = float("inf") if self.inf else self.b.start_soc * self.cap
        self.robots = [_Robot(i, start_wh) for i in range(self.w.robots)]
        self.pending: deque[float] = deque()   # durations of tasks waiting for a robot
        self.heap: list = []
        self.seq = count()
        self.free_chargers = self.d.chargers
        self.charge_queue: deque[_Robot] = deque()
        self.arrivals = 0
        self.completed = 0
        self.charges = 0
        self.busy_s = 0.0
        self.wait_s = 0.0
        self.max_queue = 0
        self.depleted_s = 0.0
        self.unservable = 0   # tasks longer than a full charge can carry, dropped so the queue keeps moving

    def _push(self, t: float, kind: int, robot_id: int = -1, value: float = 0.0) -> None:
        heapq.heappush(self.heap, (t, next(self.seq), kind, robot_id, value))

    def _soc(self, r: _Robot) -> float:
        return 1.0 if self.inf else r.energy_wh / self.cap

    def _drain(self, r: _Robot, t: float) -> None:
        """Take idle energy off a robot for the time since its last update."""
        dt = t - r.last_t
        r.last_t = t
        if self.inf or dt <= 0 or r.state not in DRAINING_STATES:
            return
        need = idle_drain_wh(self.b.idle_power_w, dt)
        if need >= r.energy_wh:
            if need > 0:
                self.depleted_s += dt * (1.0 - r.energy_wh / need)
            r.energy_wh = 0.0
        else:
            r.energy_wh -= need
        r.min_energy_wh = min(r.min_energy_wh, r.energy_wh)

    def _set_state(self, r: _Robot, t: float, state: str) -> None:
        self._drain(r, t)
        r.state = state

    def _dispatch(self, r: _Robot, t: float) -> None:
        """An idle robot decides: charge, take the next task, or wait."""
        if r.state != IDLE:
            return
        self._drain(r, t)   # decide on the charge the robot has now, not at its last state change
        has_task = bool(self.pending)
        if wants_charge(self.scn.policy, self._soc(r), has_task, t, self.b, self.p):
            if charge_target(self.scn.policy, self.p) > self._soc(r):
                return self._start_trip(r, t)
        if not has_task:
            return
        energy = task_energy_wh(self.b.drive_power_w, self.pending[0])
        if self.inf or r.energy_wh - energy >= self.b.reserve_soc * self.cap:
            duration = self.pending.popleft()
            self._set_state(r, t, BUSY)
            if not self.inf:
                r.energy_wh -= energy
                r.min_energy_wh = min(r.min_energy_wh, r.energy_wh)
            self._push(t + duration, TASK_DONE, r.id)
        elif energy > (charge_target(self.scn.policy, self.p) - self.b.reserve_soc) * self.cap:
            # Even a charge to the policy's target cannot carry this task above the reserve. Without this rule
            # every robot would shuttle to the charger forever behind it (with trip_s 0, at one instant).
            # It is dropped and counts as a lost task against the baseline.
            self.pending.popleft()
            self.unservable += 1
            self._dispatch(r, t)
        else:
            self._start_trip(r, t)   # cannot afford the next task: charge first

    def _start_trip(self, r: _Robot, t: float) -> None:
        self._set_state(r, t, TO_CHARGER)
        r.target_soc = charge_target(self.scn.policy, self.p)
        self._push(t + self.d.trip_s, AT_CHARGER, r.id)

    def _at_charger(self, r: _Robot, t: float) -> None:
        r.queued_at = t
        if self.free_chargers > 0 and not self.charge_queue:
            self._start_charge(r, t)
            return
        self._set_state(r, t, QUEUED)
        self.charge_queue.append(r)
        self.max_queue = max(self.max_queue, len(self.charge_queue))

    def _start_charge(self, r: _Robot, t: float) -> None:
        self.free_chargers -= 1
        self._set_state(r, t, CHARGING)
        duration = charge_time_s(
            self._soc(r), r.target_soc, self.cap, self.d.charger_power_w,
            self.b.knee_soc, self.b.taper_end_fraction,
        )
        self.charges += 1
        self.wait_s += t - r.queued_at
        self.busy_s += min(t + duration, self.w.horizon_s) - min(t, self.w.horizon_s)
        self._push(t + duration, CHARGE_DONE, r.id)

    def _charge_done(self, r: _Robot, t: float) -> None:
        self._drain(r, t)
        if not self.inf:
            r.energy_wh = r.target_soc * self.cap
            r.min_energy_wh = min(r.min_energy_wh, r.energy_wh)
        self._set_state(r, t, RETURNING)
        self.free_chargers += 1
        self._push(t + self.d.trip_s, BACK, r.id)
        if self.charge_queue and self.free_chargers > 0:
            self._start_charge(self.charge_queue.popleft(), t)

    def _kick_idle(self, t: float) -> None:
        """A task arrived: idle robots take it, while tasks are waiting."""
        for r in self.robots:
            if self.pending and r.state == IDLE:
                self._dispatch(r, t)

    def _window_opens(self, t: float) -> None:
        """A scheduled window opened: every idle robot decides, task or not, so low robots go to charge."""
        for r in self.robots:
            if r.state == IDLE:
                self._dispatch(r, t)

    def run(self) -> RunResult:
        tasks = make_tasks(self.w)
        self.arrivals = len(tasks)
        for arrival_t, duration in tasks:
            self._push(arrival_t, ARRIVE, value=duration)
        if self.scn.policy == "scheduled":
            for start in self.p.window_starts_s:
                if start <= self.w.horizon_s:
                    self._push(start, KICK)
        handlers = {
            ARRIVE: self._on_arrive,
            TASK_DONE: lambda r, t, _v: self._on_task_done(r, t),
            AT_CHARGER: lambda r, t, _v: self._at_charger(r, t),
            CHARGE_DONE: lambda r, t, _v: self._charge_done(r, t),
            BACK: lambda r, t, _v: self._on_back(r, t),
            KICK: lambda r, t, _v: self._window_opens(t),
        }
        while self.heap and self.heap[0][0] <= self.w.horizon_s:
            t, _, kind, robot_id, value = heapq.heappop(self.heap)
            robot = self.robots[robot_id] if robot_id >= 0 else None
            handlers[kind](robot, t, value)
        end = self.w.horizon_s
        for r in self.robots:
            self._drain(r, end)   # idle drain up to the end of the shift, also for robots that never moved again
        self.wait_s += sum(end - r.queued_at for r in self.charge_queue)   # robots still waiting at the end
        min_wh = min(r.min_energy_wh for r in self.robots)
        return RunResult(
            policy=self.scn.policy,
            chargers=self.d.chargers,
            seed=self.w.seed,
            arrivals=self.arrivals,
            completed=self.completed,
            charges_started=self.charges,
            charger_busy_s=self.busy_s,
            queue_wait_total_s=self.wait_s,
            max_queue=self.max_queue,
            min_soc=1.0 if self.inf else min_wh / self.cap,
            depleted_robot_s=self.depleted_s,
            unservable_tasks=self.unservable,
        )

    def _on_arrive(self, _robot: None, t: float, duration: float) -> None:
        self.pending.append(duration)
        self._kick_idle(t)

    def _on_task_done(self, r: _Robot, t: float) -> None:
        self.completed += 1
        self._set_state(r, t, IDLE)
        self._dispatch(r, t)

    def _on_back(self, r: _Robot, t: float) -> None:
        self._set_state(r, t, IDLE)
        self._dispatch(r, t)


def run_scenario(scenario: Scenario) -> RunResult:
    """Run one simulation of one policy with one charger count and one seed."""
    return _Sim(scenario).run()
