# Reading guide: `nav.launch.py` (starting Nav2 with your safety zones)

File: `ros2_ws/src/amr_bringup/launch/nav.launch.py`, 108 lines, plus its helper `nav_layout.py` (which nodes,
how parameters merge). Written 2026-11-29 for a reading session with Claude.
Cards: `learn/algorithms/ros2_ws__src__amr_bringup__launch__nav.launch.py.md` and `..._nav_layout.py.md`.

**Big picture first**: a **launch file** is a Python script ROS runs to start many programs (nodes) at once with
their settings. This one starts the Nav2 nodes itself instead of using Nav2's stock launch file, because the
Collision Monitor zones must come from your `decisions.yaml` (docstring 8-11).

```
 nav2_params.yaml ─┐
 collision_monitor.yaml ─┤
 zone points (zone_geometry.py ◄ decisions.yaml) ─┼─► merge_parameters() ─► one temp YAML ─► every Nav2 node
 docking.yaml (if use_docking) ─┘                  (nav_layout.py)
```

## Lines 1-13: the promise and the two run commands
4 normal start (`use_sim_time:=true`), 6 without docking (`use_docking:=false`). 10-11: every node gets *one* merged
parameter file. 12: the node list and the merge live in `nav_layout.py`, "plain Python, tested".

## Lines 27-29: importing the two helpers
27 adds this file's own folder to Python's search path, so 28-29 can import `zone_geometry` and `nav_layout`
both from the source tree and after `colcon build` installs them.

## Lines 34-57: building the one parameter file
- `load_yaml` (34-37): read one YAML file.
- `merged_parameter_file` (40-57): reads the files, computes zones with
  50 `collision_zone_parameters(load_decisions())`, merges (47-53), writes a temp file (54-56), returns its path.
  Ask: why a temp file? (Nodes take parameters as a file path; the merged result exists only in memory.)

## Lines 60-62: `is_true`
Launch arguments arrive as text; `nav_layout.parse_bool` turns true/1/yes/on into yes and false/0/no/off into
no, and stops the launch on anything else (night review 2026-11-29: `use_docking:=ture` used to mean "no docking", silently).

## Lines 65-87: `launch_setup`, the part that runs
Runs once the arguments are known (65-66). Reads the flags (67-68) and file paths (69-72), builds the merged file
(74), then creates one `Node` per entry from `node_specs(use_docking)` (77-87), each with the merged file plus
`use_sim_time` (75, 83) and any topic rename (84).

## Lines 90-108: the arguments you can change from the command line
`use_sim_time` (93), `params_file` (95), `collision_params_file` (98-100, "without the zone points"),
`use_docking` default true (101-103), `docking_params_file` (104-106). 107 `OpaqueFunction` delays `launch_setup`
until these are resolved.

## Helper `nav_layout.py`, read alongside
- 29-46 `NAV_NODES`, started always: behaviour-tree navigator, planner, controller, behaviours, velocity smoother,
  Collision Monitor, and four map servers for the keepout and speed masks.
- 32-33 and 34-39: the controller's and the recovery behaviours' `cmd_vel` are renamed `cmd_vel_nav`, so their
  commands pass through the smoother and then the Collision Monitor before reaching the wheels. (The behaviours'
  remap was missing until the night review, 2026-11-29: spins and back-ups drove the wheels directly. Nav2's own
  launch file remaps both.)
- 48-51 **watch this**: the docking server publishes `cmd_vel` "straight to the robot, so it does not pass
  through the smoother or the Collision Monitor." Same as Nav2's own launch file, but it means the last metre onto
  the charger has no Collision Monitor. A good interview question to answer honestly.
- 54-58: two lifecycle managers start last; a **lifecycle manager** walks each node from "unconfigured" to "active".
- 79-85 `node_specs`: docking server before the lifecycle managers. Docstring 9-10: without docking the manager
  must not list it, "or it waits for a node that never starts."

## Explain it back in one breath
Read the Nav2, Collision Monitor and docking settings, add the slow and stop polygons computed from your
decisions, write one merged file, and start each Nav2 node with it; the lifecycle managers then switch them on.
