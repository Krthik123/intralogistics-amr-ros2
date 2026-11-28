# Algorithm card: tests/test_ship_draft_commands.py

## 1. Purpose

Prove that every container command in `README-ship-draft.md` that starts a ROS test runs on the demo's ROS domain and Gazebo partition (the two "channel numbers" that keep robots on one PC apart). The Makefile runs the simulator on ROS_DOMAIN_ID 42 and GZ_PARTITION poc2-demo; a test started on the default domain 0 sees no robot and the P2-3 gate times out (CodeRabbit, Q10).

## 2. Inputs and outputs

- Input: `Makefile` (the `?=` defaults) and `README-ship-draft.md`.
- Output: 1 pytest result in under 1 s. Plain Python.
- Run: `python3 -m pytest projects/poc2-intralogistics-amr/tests/test_ship_draft_commands.py -q` from the repo root.

## 3. Algorithm

1. Read the default of a Makefile variable from its `NAME ?= value` line. `tests/test_ship_draft_commands.py:_makefile_default`
2. Find every `docker compose ... run ...` command in the ship draft; there must be at least one, and each must carry `-e ROS_DOMAIN_ID=<Makefile value>` and `-e GZ_PARTITION=<Makefile value>`. `tests/test_ship_draft_commands.py:test_every_compose_run_in_the_ship_draft_uses_the_makefile_domain_and_partition`

## 4. Parameters and decisions

- The values come from the Makefile, not typed in the test, so changing the domain in one place keeps the test honest.

## 5. What breaks

- A new command added to the draft without `-e ROS_DOMAIN_ID=...`: the test fails and prints the command.
- The Makefile default changes and the draft does not: the test fails.
- What it does not prove: that the command works. The README's own run is checked on the PC (step 9).

## 6. Diagram

```mermaid
flowchart LR
    A[Makefile] -->|"ROS_DOMAIN_ID ?=, GZ_PARTITION ?="| B[expected values]
    C[README-ship-draft.md] -->|docker compose run commands| D[each command]
    B --> E{both -e flags present?}
    D --> E
    E -->|yes| F[pass]
    E -->|no| G[fail, prints the command]
```
