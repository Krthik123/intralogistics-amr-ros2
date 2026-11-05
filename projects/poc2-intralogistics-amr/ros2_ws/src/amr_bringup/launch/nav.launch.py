"""Start the navigation stack for the AMR: planner, controller, costmaps, safety and filters.

Run (inside the POC2 container, after the simulation is up):
    ros2 launch amr_bringup nav.launch.py use_sim_time:=true

The nodes are started one by one here, not through nav2_bringup's navigation_launch.py, because
the Collision Monitor zones must come from decisions.yaml (see zone_geometry.py). Each node
gets one merged parameter file: nav2_params.yaml plus collision_monitor.yaml plus the two
zone point lists computed from decisions.yaml.
"""

import os
import sys
import tempfile

import yaml
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, OpaqueFunction
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node

# zone_geometry.py sits next to this file, both in the source tree and after install.
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
from zone_geometry import collision_zone_parameters, load_decisions  # noqa: E402

PKG_NAME = "amr_bringup"


def load_yaml(path):
    """Read one YAML parameter file into a dictionary."""
    with open(path, encoding="utf-8") as handle:
        return yaml.safe_load(handle)


def merged_parameter_file(nav_path, collision_path, maps_dir):
    """Write one YAML file with every node's parameters, and return its path.

    Steps: start from nav2_params.yaml; add collision_monitor.yaml; put the zone points from
    decisions.yaml into the PolygonSlow and PolygonStop blocks; point the two map servers at
    the mask files in maps/.
    """
    merged = load_yaml(nav_path)
    collision = load_yaml(collision_path)
    merged.update(collision)

    zones = collision_zone_parameters(load_decisions())
    monitor = merged["collision_monitor"]["ros__parameters"]
    for zone_name, values in zones.items():
        monitor[zone_name].update(values)

    merged["map_server_keepout"]["ros__parameters"]["yaml_filename"] = os.path.join(
        maps_dir, "keepout_mask.yaml"
    )
    merged["map_server_speed"]["ros__parameters"]["yaml_filename"] = os.path.join(
        maps_dir, "speed_mask.yaml"
    )

    handle, path = tempfile.mkstemp(prefix="amr_nav_", suffix=".yaml")
    with os.fdopen(handle, "w", encoding="utf-8") as out:
        yaml.safe_dump(merged, out, sort_keys=False)
    return path


def launch_setup(context, *args, **kwargs):
    """Runs when the launch arguments are known, so the file paths can be resolved."""
    use_sim_time = LaunchConfiguration("use_sim_time").perform(context).lower() == "true"
    nav_path = LaunchConfiguration("params_file").perform(context)
    collision_path = LaunchConfiguration("collision_params_file").perform(context)
    maps_dir = os.path.join(get_package_share_directory(PKG_NAME), "maps")

    params = merged_parameter_file(nav_path, collision_path, maps_dir)
    sim = {"use_sim_time": use_sim_time}

    def node(package, executable, name, remap=None):
        return Node(
            package=package,
            executable=executable,
            name=name,
            output="screen",
            parameters=[params, sim],
            remappings=remap or [],
        )

    return [
        # Behaviour tree navigator and its servers.
        node("nav2_bt_navigator", "bt_navigator", "bt_navigator"),
        node("nav2_planner", "planner_server", "planner_server"),
        # The controller publishes cmd_vel_nav; the smoother and the Collision Monitor follow it.
        node("nav2_controller", "controller_server", "controller_server",
             remap=[("cmd_vel", "cmd_vel_nav")]),
        node("nav2_behaviors", "behavior_server", "behavior_server"),
        node("nav2_velocity_smoother", "velocity_smoother", "velocity_smoother"),
        node("nav2_collision_monitor", "collision_monitor", "collision_monitor"),
        # Keepout and speed masks: one map server each, then one info server each.
        node("nav2_map_server", "map_server", "map_server_keepout"),
        node("nav2_map_server", "map_server", "map_server_speed"),
        node("nav2_map_server", "costmap_filter_info_server", "costmap_filter_info_server"),
        node("nav2_map_server", "costmap_filter_info_server", "speed_filter_info_server"),
        # Lifecycle managers move each group of nodes from unconfigured to active, in order.
        node("nav2_lifecycle_manager", "lifecycle_manager", "lifecycle_manager_filters"),
        node("nav2_lifecycle_manager", "lifecycle_manager", "lifecycle_manager_navigation"),
    ]


def generate_launch_description():
    config_dir = os.path.join(get_package_share_directory(PKG_NAME), "config")
    return LaunchDescription([
        DeclareLaunchArgument("use_sim_time", default_value="true",
                              description="true when the simulator publishes /clock"),
        DeclareLaunchArgument("params_file",
                              default_value=os.path.join(config_dir, "nav2_params.yaml"),
                              description="Nav2 parameters: planner, controller, costmaps, masks"),
        DeclareLaunchArgument("collision_params_file",
                              default_value=os.path.join(config_dir, "collision_monitor.yaml"),
                              description="Collision Monitor parameters without the zone points"),
        OpaqueFunction(function=launch_setup),
    ])
