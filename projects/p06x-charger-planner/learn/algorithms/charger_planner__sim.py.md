# Algorithm card: charger_planner/sim.py

## 1. Purpose

Runs one shift of a warehouse fleet as a discrete-event simulation: tasks arrive, robots take them, drain energy, queue for chargers, charge, and return. It reports how many tasks finished and how the chargers were used.

## 2. Inputs and outputs

- run_scenario: a Scenario (policy, Battery, Dock, PolicyParams, Workload, infinite_battery flag); returns a RunResult with completed tasks, charge sessions, charger-seconds busy, queue wait (including robots still waiting at the end), longest queue, lowest state of charge, robot-seconds at zero charge, and tasks dropped because no charge could carry them.
- make_tasks: a Workload; returns a list of (arrival seconds, duration seconds) pairs over the horizon, 240 per hour for 8 hours in the demo.

## 3. Algorithm

1. Generate the task list from the seed: exponential gaps between arrivals (Poisson process) and exponential task durations. The same seed gives the same tasks for every policy, so policies are compared on identical work. `charger_planner/sim.py:make_tasks`
2. Put every arrival, and the scheduled window openings, on one time-ordered heap. `charger_planner/sim.py:_Sim.run`
3. On arrival, add the task to a shared queue and offer it to idle robots. When a scheduled window opens, every idle robot decides, even with no task waiting, so a low robot goes to charge. `charger_planner/sim.py:_Sim._on_arrive`, `charger_planner/sim.py:_Sim._kick_idle`, `charger_planner/sim.py:_Sim._window_opens`
4. An idle robot first takes off the idle drain since its last change, so it decides on the charge it has now. Then it asks the policy whether to charge. If yes and charging would raise its level, it drives to a charger. `charger_planner/sim.py:_Sim._dispatch`, `charger_planner/sim.py:_Sim._start_trip`
5. Otherwise it takes the next task if the energy for that task leaves at least the reserve. If not, it charges first, unless even a charge to the policy's target could not carry the task above the reserve: then the task is dropped and counted as lost (without this, every robot would shuttle to the charger forever behind it). Taking a task subtracts the task energy at once. `charger_planner/sim.py:_Sim._dispatch`
6. Between events, idle, travelling and queued robots lose idle energy in proportion to time. Robots that are busy or charging are not drained by this rule. `charger_planner/sim.py:_Sim._drain`
7. At the charger, a robot starts charging if a charger is free and nobody is queued; otherwise it waits in a first-in first-out queue. `charger_planner/sim.py:_Sim._at_charger`, `charger_planner/sim.py:_Sim._start_charge`
8. When a charge ends, energy is set to the target, the charger is freed, the next queued robot starts, and the robot drives back. `charger_planner/sim.py:_Sim._charge_done`, `charger_planner/sim.py:_Sim._on_back`
9. When a task ends, the robot is idle again and decides what to do next. `charger_planner/sim.py:_Sim._on_task_done`
10. At the end of the shift, every robot is drained up to the horizon and the waits of robots still in the queue are added, then the results are counted. `charger_planner/sim.py:_Sim.run`

## 4. Parameters and decisions

- All physical values come from contracts/decisions.yaml through planner.py: capacity, powers, start charge, reserve, critical, trip time, charger power.
- The event order is a modelling choice: charging and tasks are decided only at events, not continuously.
- infinite_battery is set only for the baseline, so the baseline has the same tasks and no energy limit.

## 5. What breaks

- Trip time too long: robots spend the shift driving and throughput falls even with many chargers.
- Charger count too low: the queue grows, robots wait with idle drain, and some reach zero charge (depleted_robot_s rises). This is the main failure the planner is looking for.
- Reserve too high: robots refuse tasks they could finish and make extra trips.
- Depleted time is an upper bound: it counts a whole interval if the battery empties inside it, so it can overstate by up to one interval.
- Mean queue wait per charge includes waits that had not ended at shift end, divided by the charges that started, so a long final queue raises it.
- A task longer than one full charge can carry is dropped as lost; a real robot might split it or charge mid-task.
- Tasks still running at shift end are not counted, which slightly lowers every run and the baseline alike.

## 6. Diagram

```mermaid
flowchart LR
    A[arrival or window] --> B[event heap]
    B --> C{kind}
    C -->|arrive| D[shared task queue]
    C -->|task done| E[robot idle]
    C -->|at charger| F[free charger?]
    F -->|yes| G[charge]
    F -->|no| H[wait in queue]
    G --> I[charge done]
    I --> J[drive back]
    J --> E
    E --> K[dispatch: charge or take task]
    D --> K
```
