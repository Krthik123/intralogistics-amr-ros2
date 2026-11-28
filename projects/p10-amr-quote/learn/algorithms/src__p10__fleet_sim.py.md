# Algorithm card: src/p10/fleet_sim.py

## 1. Purpose

Plays tote moves on the buyer's floor in simulated time: orders arrive at random, robots drive to pick stations and docks, and the run reports how many orders finish, how busy the robots are, and how many robots are enough. It does not model traffic, collisions or charging.

## 2. Inputs and outputs

- Inputs: a `FloorGraph` (nodes with x and y in metres, one-way edges with `length_m`), a `SiteProfile` (orders per hour), `Decisions` (speed in m/s, load and unload seconds, availability fraction, sim hours, warm-up hours, peak factor, seed, max robots, utilisation target).
- `make_tasks` output: a list of `Task` with `release_s` in seconds from the start of the run, sorted by time.
- `run_fleet` output: one `SimResult` with throughput in orders per hour, mean utilisation as a fraction 0 to 1, and mean seconds from release to delivery.
- `search` output: one `SearchRow` per robot count tried, the last one marked `meets_target`.
- No rupees enter this file.

## 3. Algorithm

1. Draw order times as a Poisson process: random exponential gaps with mean 3600 / orders-per-hour seconds, thinned so the busiest hour (centred on the middle of the run) runs at peak_factor times the rate. The same seed gives the same list. `src/p10/fleet_sim.py:make_tasks`
2. Find the shortest drive distance between two nodes on the aisle graph by Dijkstra's method: always expand the closest unvisited node first, using a heap. `src/p10/fleet_sim.py:_dijkstra`
3. Cache one Dijkstra run per start node so each pair of nodes is looked up once. `src/p10/fleet_sim.py:_Distances.metres`
4. Work out the longest single tote move from any dock, so orders released too late to finish are not counted as unserved only because the clock stopped. `src/p10/fleet_sim.py:_worst_single_task_s`
5. Run a discrete-event loop: a heap of release and finish events in time order. A release joins the back of one first-come queue. After each event, every idle robot (lowest number first) takes the task at the front of the queue. `src/p10/fleet_sim.py:run_fleet`
6. Time one trip as drive from the robot's position to the pick and then to the dock, plus two stops (load and unload), all divided by availability, so a robot that is up 92 % of the time takes 1 / 0.92 longer. `src/p10/fleet_sim.py:run_fleet`
7. Add up busy seconds only inside the counted window (after warm-up, before the counted end). `src/p10/fleet_sim.py:run_fleet`
8. Try 1, 2, ... robots on the same task list, and stop at the first count with no unserved orders and utilisation at or under target. `src/p10/fleet_sim.py:search`
9. Turn the search rows into one plain sentence for the report. `src/p10/fleet_sim.py:explain_search`

## 4. Parameters and decisions

- `speed_m_per_s` (m/s), `load_unload_s` (s), `availability` (fraction): `decisions.yaml` robot section. Coder defaults, untested on a real AMR.
- `sim_hours`, `warmup_hours` (h): `decisions.yaml` sim section. Coder defaults.
- `peak_factor` (multiplier, 1 or more): busiest-hour rate. Coder default.
- `random_seed`: makes a quote reproducible.
- `max_robots`, `utilisation_target` (fraction): the search limits. Coder defaults.
- The counted window is the run minus warm-up minus the worst single-task time. This is a rule chosen by the coder, not a figure from a site.

## 5. What breaks

- Availability typed as 92 instead of 0.92: the trip time would be divided by 92, so robots would look almost instant. The contract check in `contracts/p10_types.py` stops this.
- Warm-up longer than the run: the counted window is empty and utilisation has no meaning. `run_fleet` raises before it divides.
- Peak factor below 1: the busiest hour would be quieter than the rest. `make_tasks` refuses it.
- Disconnected aisles (one-way gaps): some pick or dock cannot be reached, so `_Distances.metres` raises and names the nodes.
- Real floors with crossing traffic: robots in the simulator never wait for each other, so trips run faster than on a real floor and the simulator can show fewer robots than a real floor needs. The module docstring and the quote say traffic is not modelled.

## 6. Diagram

```mermaid
flowchart LR
    A[Poisson orders] --> B[release events]
    B --> C[FIFO queue]
    C --> D{idle robot?}
    D -->|yes| E[trip time: drive + stops / availability]
    E --> F[finish event]
    F --> D
    D -->|no| C
```
