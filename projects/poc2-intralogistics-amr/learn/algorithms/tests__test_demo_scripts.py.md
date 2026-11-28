# Algorithm card: tests/test_demo_scripts.py

## 1. Purpose

Prove, without starting anything, that `make demo` and the video script would run their commands in the right order and that every container carries `ROS_DOMAIN_ID` and `GZ_PARTITION`, so a demo's ROS and Gazebo traffic stays apart from a simulator started with other IDs (for example a plain `make sim`). The tests check that the IDs are passed on, not that isolation works live; and two demos with the same IDs, or any two demos over MQTT, are not separated (the demo refuses to start a second one).

## 2. Inputs and outputs

- Input: `tools/demo.sh` and `tools/record_demo_video.sh`, always with `--dry-run`; the Makefile through `make -n`.
- Output: 32 pytest results in under 1 s (11 from round 2, 15 added in round 3 for the old make targets, 3 for the video's --factory flag, 3 from the CodeRabbit Q10 fixes). No Docker, no ROS, no network.
- Run: `python3 -m pytest projects/poc2-intralogistics-amr/tests/test_demo_scripts.py -q` from the repo root.

## 3. Algorithm

1. Run a script with `--dry-run` in a clean environment (any `ROS_DOMAIN_ID` or `GZ_PARTITION` from the shell removed) and keep the printed `+ ...` lines, with the shell quoting undone. `tests/test_demo_scripts.py:_commands`
2. Both scripts pass `bash -n` (a syntax check that runs nothing). `tests/test_demo_scripts.py:test_scripts_parse`
3. The steps appear in order: build, screen access, broker, stack, dashboard, then cleanup. `tests/test_demo_scripts.py:test_dry_run_prints_the_steps_in_order`
4. Inside the stack command: sim, then localization, then Nav2, then the bridge. `tests/test_demo_scripts.py:test_stack_starts_sim_then_localize_then_nav_then_bridge`
5. With IDs 43 / poc2-b, both container runs carry both values, the domain ID twice (container variable and shell export). `tests/test_demo_scripts.py:test_every_container_run_carries_both_isolation_variables`
6. A domain ID of 150 or "x", or a partition with a space, is refused with exit 2. `tests/test_demo_scripts.py:test_bad_ids_are_refused`
7. The video dry run includes the demo's steps, starts ffmpeg x11grab before the order, and the order holds the mission stations. `tests/test_demo_scripts.py:test_record_dry_run_includes_the_demo_and_sends_the_mission_stations`
7b. With `--factory` the order holds `mission_factory.yaml`'s two stations and not the warehouse ones; without it the warehouse order is unchanged; a misspelt flag stops with exit 2 (backlog Q8, 2026-11-29). `tests/test_demo_scripts.py:test_record_factory_flag_sends_the_factory_mission`, `test_record_without_the_flag_still_sends_the_warehouse_order`, `test_record_refuses_an_unknown_flag`
8. `make -n demo ROS_DOMAIN_ID=44 GZ_PARTITION=poc2-c` prints exactly the script call with those values. `tests/test_demo_scripts.py:test_make_n_demo_passes_the_ids`

## 3b. Round 3 additions (old make targets, 2026-11-29)

1. For each of `build-ws`, `sim`, `slam`, `localize`, `test`, `make -n` (print, do not run) shows `-e ROS_DOMAIN_ID=42 -e GZ_PARTITION=poc2-demo` on every container run. `tests/test_demo_scripts.py:test_make_n_old_targets_carry_the_shared_default`
2. The same with 43 / poc2-b on the command line. `tests/test_demo_scripts.py:test_make_n_old_targets_pass_overrides`
3. `sim`, `slam`, `localize` and `demo` share one default, so they still talk to each other. `tests/test_demo_scripts.py:test_one_shared_default_for_old_targets_and_demo`
4. `make ids` refuses 150, "x" and a partition with a space. `tests/test_demo_scripts.py:test_make_ids_refuses_bad_values`
5. `demo.sh` checks for other running amr containers. `tests/test_demo_scripts.py:test_demo_preflight_refuses_other_amr_containers`
6. A dry run with no IDs in the shell still prints the defaults 42 / poc2-demo, never ROS's own default 0. `tests/test_demo_scripts.py:test_default_ids_differ_from_an_unset_run`

## 3c. CodeRabbit Q10 additions (2026-11-29)

1. While another process holds the demo lock file, a second `demo.sh` stops with exit 1 and says another demo is starting: two demos that passed preflight at the same moment used to both start. `tests/test_demo_scripts.py:test_a_second_demo_is_refused_while_the_lock_is_held`
2. The lock (`flock -n 9`) is taken before preflight, and a dry run never touches the lock file. `tests/test_demo_scripts.py:test_the_lock_comes_before_preflight_and_dry_runs_skip_it`
3. The video script starts the demo with its input from `/dev/null`: as a background job it would otherwise be stopped when it reads the terminal, and the recording would hang. `tests/test_demo_scripts.py:test_record_starts_the_demo_without_terminal_input`

## 4. Parameters and decisions

- Only `--dry-run` is tested; whether the demo really works needs the PC with the simulator (ship-plan step 9).
- The default IDs (42, poc2-demo) are checked so a change to them is a deliberate edit.

## 5. What breaks

- Someone adds a container run without the two `-e` flags: step 5 fails, which is the point.
- Changing the printed format of `run` (the `+ ` prefix): every order test fails; update `_commands`.
- `make` missing: the last test is skipped with a reason.

## 6. Diagram

```mermaid
flowchart LR
    S["demo.sh --dry-run"] --> C["printed commands"]
    C --> O["order check"]
    C --> I["both IDs on every run"]
    B["bad IDs"] -->|exit 2| R["refusal check"]
    V["record --dry-run"] --> F["ffmpeg before order"]
    M["make -n demo"] --> E["exact call"]
```
