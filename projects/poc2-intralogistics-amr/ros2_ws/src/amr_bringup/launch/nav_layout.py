"""Which navigation nodes nav.launch.py starts, and the one merged parameter set they share.

Plain Python (PyYAML-free, no ROS imports), so the tests can check the node list and the
merged parameters on any PC. nav.launch.py turns each NodeSpec into a launch_ros Node.

The docking server (opennav_docking, Nav2 Jazzy) is optional: with use_docking it is added to
the node list, its parameters (docking.yaml) are merged in, and its name is appended to
lifecycle_manager_navigation's node_names so it is configured and activated with Nav2.
Without docking, the lifecycle manager must NOT list it, or it waits for a node that never
starts.
"""

from __future__ import annotations

import copy
import os
from typing import Any, NamedTuple


class NodeSpec(NamedTuple):
    package: str
    executable: str
    name: str
    remap: tuple[tuple[str, str], ...] = ()


# Started always, in this order. The controller publishes cmd_vel_nav; the velocity smoother
# and the Collision Monitor follow it (nav2_params.yaml, collision_monitor.yaml).
NAV_NODES: tuple[NodeSpec, ...] = (
    NodeSpec("nav2_bt_navigator", "bt_navigator", "bt_navigator"),
    NodeSpec("nav2_planner", "planner_server", "planner_server"),
    NodeSpec("nav2_controller", "controller_server", "controller_server",
             (("cmd_vel", "cmd_vel_nav"),)),
    # Recoveries (spin, back up, drive on heading) also publish cmd_vel_nav, so they pass through the
    # smoother and the Collision Monitor too. Nav2 Jazzy's navigation_launch.py remaps it the same way:
    # remappings=remappings + [('cmd_vel', 'cmd_vel_nav')]. (Night review 2026-11-29: this remap was missing,
    # so recoveries drove the wheels directly.)
    NodeSpec("nav2_behaviors", "behavior_server", "behavior_server",
             (("cmd_vel", "cmd_vel_nav"),)),
    # The smoother reads cmd_vel_nav and writes cmd_vel_smoothed. Nav2 Jazzy's navigation_launch.py
    # (lines 214-215): remappings=remappings + [('cmd_vel', 'cmd_vel_nav')]. Without it the smoother
    # listened on cmd_vel, nothing reached the wheels, and every goal aborted (found live 2026-12-01).
    NodeSpec("nav2_velocity_smoother", "velocity_smoother", "velocity_smoother",
             (("cmd_vel", "cmd_vel_nav"),)),
    NodeSpec("nav2_collision_monitor", "collision_monitor", "collision_monitor"),
    NodeSpec("nav2_map_server", "map_server", "map_server_keepout"),
    NodeSpec("nav2_map_server", "map_server", "map_server_speed"),
    NodeSpec("nav2_map_server", "costmap_filter_info_server", "costmap_filter_info_server"),
    NodeSpec("nav2_map_server", "costmap_filter_info_server", "speed_filter_info_server"),
)

# Same package, executable and node name as Nav2 Jazzy's own navigation_launch.py
# (nav2_bringup). No cmd_vel remap there either: the docking controller publishes cmd_vel
# straight to the robot, so it does not pass through the smoother or the Collision Monitor.
DOCKING_NODE = NodeSpec("opennav_docking", "opennav_docking", "docking_server")
DOCKING_SECTION = "docking_server"

# Started last: each lifecycle manager moves its group of nodes from unconfigured to active.
LIFECYCLE_NODES: tuple[NodeSpec, ...] = (
    NodeSpec("nav2_lifecycle_manager", "lifecycle_manager", "lifecycle_manager_filters"),
    NodeSpec("nav2_lifecycle_manager", "lifecycle_manager", "lifecycle_manager_navigation"),
)


TRUE_WORDS = ("true", "1", "yes", "on")
FALSE_WORDS = ("false", "0", "no", "off")


def parse_bool(name: str, text: str) -> bool:
    """A launch argument as true or false; anything else stops the launch.

    Before the night review (2026-11-29) only "true" counted as true, so use_docking:=1 or a typo such
    as use_docking:=ture quietly started Nav2 WITHOUT the docking server.
    """
    word = text.strip().lower()
    if word in TRUE_WORDS:
        return True
    if word in FALSE_WORDS:
        return False
    raise ValueError(f"launch argument {name}:={text!r} must be true or false")


def node_specs(use_docking: bool) -> list[NodeSpec]:
    """Every node to start, in order. The docking server comes before the lifecycle managers."""
    nodes = list(NAV_NODES)
    if use_docking:
        nodes.append(DOCKING_NODE)
    nodes.extend(LIFECYCLE_NODES)
    return nodes


def merge_parameters(
    nav: dict[str, Any],
    collision: dict[str, Any],
    zones: dict[str, dict[str, Any]],
    maps_dir: str,
    docking: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """One parameter dictionary for every node; the inputs are left unchanged.

    Steps: copy nav2_params; add the Collision Monitor block; put the zone points into
    PolygonSlow and PolygonStop; point the two mask map servers at maps_dir; remove any
    docking_server block and lifecycle entry the inputs carry; then, if docking is given, add
    its docking_server block and list docking_server once, last, in the navigation lifecycle
    manager's node_names.
    """
    merged = copy.deepcopy(nav)
    merged.update(copy.deepcopy(collision))

    monitor = merged["collision_monitor"]["ros__parameters"]
    for zone_name, values in zones.items():
        monitor[zone_name].update(values)

    merged["map_server_keepout"]["ros__parameters"]["yaml_filename"] = os.path.join(
        maps_dir, "keepout_mask.yaml"
    )
    merged["map_server_speed"]["ros__parameters"]["yaml_filename"] = os.path.join(
        maps_dir, "speed_mask.yaml"
    )

    manager = merged["lifecycle_manager_navigation"]["ros__parameters"]
    # Start from a list without the docking server, even if a custom params_file already lists it:
    # the server is listed only when it is really started (both or neither).
    names = [name for name in manager["node_names"] if name != DOCKING_NODE.name]
    merged.pop(DOCKING_SECTION, None)
    if docking is not None:
        if DOCKING_SECTION not in docking:
            raise ValueError(f"docking parameters have no top-level {DOCKING_SECTION!r} block")
        merged[DOCKING_SECTION] = copy.deepcopy(docking[DOCKING_SECTION])
        names.append(DOCKING_NODE.name)
    manager["node_names"] = names
    return merged
