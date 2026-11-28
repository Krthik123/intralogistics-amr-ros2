# Algorithm card: tests/test_fleet_sim.py

## 1. Purpose

Checks the fleet simulator against cases with known answers: a hand-built two-station floor, an exact travel time, same seed same result, and more robots never lower throughput. It also runs the search and prints the reason it stopped, so a reader can see the number and why.

## 2. Inputs and outputs

- Inputs: a floor built inside the test (docks at 0 m and 30 m, pick stations at 10 m and 20 m, two-way aisles of 10 m), and decisions built inside the test with speed, stop time and availability set by the test.
- Output: pytest pass or fail. The search test prints one line of reason and one table row per robot count.

## 3. Algorithm

1. Build the floor by hand, so no loader is used. `tests/test_fleet_sim.py:line_floor`
2. Build decisions with rupee values null, to show the simulator never reads them. `tests/test_fleet_sim.py:make_decisions`
3. Check that one robot at light load has utilisation under 1 and serves every order. `tests/test_fleet_sim.py:test_light_load_one_robot_utilisation_under_one`
4. Check the same seed gives the same orders and the same result, and a different seed gives different orders. `tests/test_fleet_sim.py:test_same_seed_gives_same_tasks_and_same_result`
5. Check release times are sorted and inside the run. `tests/test_fleet_sim.py:test_task_release_times_are_sorted_inside_the_run`
6. Check throughput never falls as robots are added, on three seeds and robots 1 to 5. `tests/test_fleet_sim.py:test_more_robots_never_give_lower_throughput`
7. Check one trip of 30 m plus two 5-second stops gives exactly 40 seconds. `tests/test_fleet_sim.py:test_exact_travel_time_on_known_distances`
8. Check availability 0.5 doubles the same trip to 80 seconds. `tests/test_fleet_sim.py:test_availability_stretches_the_same_trip`
9. Run the search on the two-station floor, print the reason, and check the last row is the only one that meets target. `tests/test_fleet_sim.py:test_search_on_two_station_floor_returns_a_fleet_with_a_reason`

## 4. Parameters and decisions

- Speed 1.0 or 1.2 m/s, stop 5 or 20 s, availability 1.0 or 0.5: set by the test to make arithmetic exact. Not site values.
- Search case: 120 orders per hour, seed 1, target 0.8: the example floor's order rate, with the coder's defaults.
- Throughput monotonicity is checked on a sample of seeds and robot counts, not proven for all inputs.

## 5. What breaks

- A change to the stop-time rule (for example one stop instead of two) breaks the 40-second test on purpose.
- If the simulator started reading rupee values, the null decisions in the test would raise and the tests would fail.
- A seed change in `random` ordering would change the printed search table but not the pass or fail result.

## 6. Diagram

```mermaid
flowchart LR
    G[hand-built floor] --> R[run_fleet]
    D[test decisions] --> R
    R --> A{known answer?}
    A -->|yes| P[pass]
    A -->|no| F[fail with the number]
```
