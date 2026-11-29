# Algorithm card: tests/test_robustness_seeded.py

## 1. Purpose

Throw many seeded random inputs at the three core files (mission logic, safety zones, factory quote) and check that each one either gives a sane answer or refuses with a clear error. Never a crash, a NaN, or a run that eats memory. The pinned tests at the bottom are the exact inputs the Q28 probe found broken on 2026-11-29.

**Seeded random input** = random values drawn from `random.Random(seed)`. The same seed always gives the same values, so a failure comes back every time and can be debugged.

## 2. Inputs and outputs

- Input: `mission_logic.py`, `zone_geometry.py`, `tools/factory_quote.py` and `quote/factory_inputs.yaml`. Four fixed seeds: 1, 7, 2026, 20261129.
- Output: pytest results, 41 tests, about 1.5 s. Plain Python (PyYAML and pytest), no ROS, no simulator, no new library.
- Run: `python3 -m pytest projects/poc2-intralogistics-amr/tests/test_robustness_seeded.py -q` from the repo root.

## 3. Algorithm

1. Mission: for each seed, build 200 missions with random retry rules and 1 to 5 goals. Feed random outcomes until the mission ends. Check that it ends within goals x (retries + 1) results, ends `done` or `failed`, logs every result, never logs an attempt above retries + 1, and refuses a result after the end.
2. Zones: for each seed, try 300 random stop distances, slow distances and speeds, including NaN and infinity. Either `ValueError`, or both polygons have only finite corners and the stop zone ends inside the slow zone.
3. Robot size: for each seed, write 20 small robot model files with random box lengths and positions. Either `ValueError`, or the front is finite and above 0.
4. Quote: for each seed, change 12 random inputs to 0, -1, a million, NaN, infinity or a nearby value. Either `InputError`, or the quote has at least 1 robot and 1 charger, finite capex, and a positive payback or "never".
5. Pinned: an empty goal list, NaN or infinite station coordinates, infinite zone distances, NaN or negative box sizes, and 12 quote inputs that used to crash or grow memory. Each one must now be refused by name.
6. Coverage guard: every number in the inputs file must have a range in `INPUT_RANGES`, so a new input cannot skip the check.

## 4. Parameters and decisions

- Seeds and loop counts are kept small on purpose. The first probe used unbounded values and grew to 8 GB on a PC also running a game. Every later probe ran under `ulimit -v 2000000` (2 GB) and `timeout 120`.
- The quote's upper caps (for example `sim_hours` up to 168, `max_robots` up to 50) are assumed, not sourced. They keep the simulators bounded.

## 5. What breaks

- A new input is added to `factory_inputs.yaml` without a range: `test_every_number_the_quote_reads_has_a_range` fails and names it.
- A range check is removed: its pinned test fails. Without the 2 GB cap, the memory cases can fill the PC's RAM again, so run this file with the cap when changing `INPUT_RANGES`.
- A pinned test removed on the old code: checked on 2026-11-29 by putting back the three files from before commit `243d1b8`. 19 of the 21 ROS-free pinned cases failed, and the 4 memory cases hit `MemoryError` at the 2 GB cap in the probe.

## 6. Diagram

```mermaid
flowchart LR
    S["seed"] --> G["random inputs"]
    G --> ML["mission_logic"]
    G --> ZG["zone_geometry"]
    G --> FQ["factory_quote"]
    ML --> C{"sane answer or clear error?"}
    ZG --> C
    FQ --> C
    C -->|no| F["test fails, prints the seed"]
    P["pinned bad inputs"] -->|must be refused| C
```
