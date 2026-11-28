# Decision for Karthik: docking drives past the Collision Monitor

Written 2026-11-29 (backlog Q7). Nothing here is changed yet: this note asks you to pick an option.

## The problem in one picture

```
 controller ─┐
 behaviours ─┴─► cmd_vel_nav ─► velocity smoother ─► cmd_vel_smoothed ─► Collision Monitor ─► cmd_vel ─► wheels
 docking server ───────────────────────────────────────────────────────────────────────────► cmd_vel ─► wheels
                       (last stretch onto the charger: no smoother, no stop zone)
```

During docking (staging pose 0.7 m out, then onto the charger) the robot's speed commands skip your slow and stop
zones. If a person or a pallet is between the staging pose and the charger, only the docking server's own check can
stop the robot.

(Fixed tonight, separate from this decision: the recovery behaviours (spin, back up) also skipped the monitor; they
now go through it like Nav2's own launch file, commit 51d6845.)

## What the official sources say

Official = the Nav2 repository (navigation2, branch jazzy). The docs.nav2.org pages for the docking server and the
Collision Monitor returned 404 when fetched tonight, so the quotes come from the repository itself.

- Nav2's own launch file starts the docking server with no `cmd_vel` remap, while the controller and the behaviour
  server get one. `nav2_bringup/launch/navigation_launch.py`: docking node `remappings=remappings,` where
  `remappings = [('/tf', 'tf'), ('/tf_static', 'tf_static')]`; controller and behaviours
  `remappings=remappings + [('cmd_vel', 'cmd_vel_nav')],`. So the bypass is Nav2's default, not our mistake.
- The docking controller has its own collision check. `nav2_docking/README.md`, configuration table:
  - `controller.use_collision_detection`: "Whether to use collision detection to avoid obstacles", bool, default `true`
  - `controller.costmap_topic`: "The topic to use for the costmap", default `"local_costmap/costmap_raw"`
  - `controller.footprint_topic`: "The topic to use for the robot's footprint", default `"local_costmap/published_footprint"`
  - `controller.projection_time`: "Time to look ahead for collisions (s).", default 5.0
  - `controller.dock_collision_threshold`: "Distance (m) from the dock pose to ignore collisions.", default 0.3
- Nav2's sample settings (`nav2_bringup/params/nav2_params.yaml`, `docking_server.controller`) cap the docking speed:
  `v_linear_min: 0.15`, `v_linear_max: 0.15`, `use_collision_detection: true`, `projection_time: 5.0`,
  `simulation_step: 0.1`, `dock_collision_threshold: 0.3`.
  Note: the README names the step `simulation_time_step`, the sample file `simulation_step`; check which one the
  installed version accepts (`ros2 param list /docking_server` on the PC) before writing it.
- Second-hand, from our own research (`docs/proposals/poc1-poc2-24h-research-plan-2026-11-04.md` line 280, a vendor
  blog, not the standard): a 0.3 m/s cap applies "where personnel detection is muted or not fully effective, for
  example when docking".
- Not quoted, from the code as remembered: the docking server publishes on the topic `cmd_vel`. Confirm on the PC with
  `ros2 node info /docking_server` (part of gate P2-4).

Our `config/docking.yaml` has no `controller:` block, so today the defaults apply: collision detection ON against the
local costmap, ignored within 0.3 m of the dock pose; the docking speed is whatever the default is (not checked).

## Options

| | What | Good | Bad | Work |
|---|---|---|---|---|
| A | Keep Nav2's layout. Write the `controller:` block into `docking.yaml` explicitly: collision detection on, speed capped at 0.15 m/s, threshold 0.3 m. Test that the keys are there. | Uses Nav2's own check, so the robot still stops for things in the local costmap while docking. Slow speed limits harm. Small change, no new code. | The check uses the costmap (what the lidar saw, inflated), not your stop zone. Last 0.3 m has no check at all. | 30 min |
| B | Send docking commands into the Collision Monitor too (remap docking `cmd_vel` to `cmd_vel_smoothed`). | One safety layer for every motion. | Your stop zone reaches 0.75 m. On a real floor the charger stands at a wall, so the wall is always inside the zone and docking can never finish. Works in our sim only because the charger is below the lidar. | 15 min, then breaks in a real plant |
| C | B plus a smaller zone while docking (switch polygons when the dock step starts). | Closest to how certified AMRs "mute" fields near a dock. | Needs zone switching in the mission node; not checked that Nav2 Jazzy's Collision Monitor supports changing polygons at run time. | 1-2 days, research first |
| D | For a product: a safety-rated lidar with hardware fields and muting during docking, wired to a safety PLC. | The real answer (ISO 3691-4 style). | Hardware, money; outside the $0 POC. | Product phase |

## Recommendation

**A now, D in the product story.** A makes the existing protection visible and tested instead of an unwritten default,
and caps the speed in the one place where your zones do not apply. B looks safer but fails at the first real charger
on a wall. In interviews, say: "docking bypasses the software monitor, as in Nav2's default; I capped the speed and
kept the docking controller's own collision check; a product needs a safety lidar with muting fields."

## What A would change (proposed text, not applied)

`ros2_ws/src/amr_bringup/config/docking.yaml`, under `docking_server: ros__parameters:` add:

```yaml
    controller:
      use_collision_detection: true      # Nav2 README: "Whether to use collision detection to avoid obstacles"
      costmap_topic: "local_costmap/costmap_raw"
      footprint_topic: "local_costmap/published_footprint"
      projection_time: 5.0               # s to look ahead for collisions
      dock_collision_threshold: 0.3      # m from the dock pose where collisions are ignored (touching the charger)
      v_linear_min: 0.15                 # m/s, Nav2 sample value
      v_linear_max: 0.15                 # m/s, cap while the Collision Monitor is bypassed
```

plus a test in `amr_tests/test_docking.py` that these keys are present, collision detection is true and
`v_linear_max` is at most 0.3 m/s. The time-step key is left out until its name is checked on the PC.

To approve, type: **"Apply option A from the docking safety note."**

**Ready to merge (backlog Q21, 2026-11-29):** option A is applied, exactly as above, on its own local branch
`build/poc2-docking-optiona` (commit `0030ff2`, cut from `build/poc2-flow2` at `951d9c3`; not merged, not pushed).
The seven keys and values match the image's own `nav2_params.yaml` (`docking_server.controller`, lines 44-52); the new
test `test_docking_controller_keeps_its_collision_check_and_a_speed_cap` fails on today's file and passes there
(docking + nav-config: 39 pass, 2 skipped). On yes: `git merge build/poc2-docking-optiona` on `build/poc2-flow2`.
