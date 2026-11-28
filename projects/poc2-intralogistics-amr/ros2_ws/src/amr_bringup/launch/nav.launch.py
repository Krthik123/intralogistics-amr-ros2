"""Start the navigation stack for the AMR: planner, controller, costmaps, safety, filters, docking.

Run (inside the POC2 container, after the simulation is up):
    ros2 launch amr_bringup nav.launch.py use_sim_time:=true
Without the docking server:
    ros2 launch amr_bringup nav.launch.py use_docking:=false

The nodes are started one by one here, not through nav2_bringup's navigation_launch.py, because
the Collision Monitor zones must come from decisions.yaml (see zone_geometry.py). Each node
gets one merged parameter file: nav2_params.yaml plus collision_monitor.yaml plus the two
zone point lists computed from decisions.yaml, plus docking.yaml when use_docking is true.
Which nodes start, and how the parameters merge, lives in nav_layout.py (plain Python, tested).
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

# zone_geometry.py and nav_layout.py sit next to this file, in the source tree and after install.
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
from zone_geometry import collision_zone_parameters, load_decisions  # noqa: E402
from nav_layout import merge_parameters, node_specs, parse_bool  # noqa: E402

PKG_NAME = "amr_bringup"


def load_yaml(path):
    """Read one YAML parameter file into a dictionary."""
    with open(path, encoding="utf-8") as handle:
        return yaml.safe_load(handle)


def merged_parameter_file(nav_path, collision_path, maps_dir, docking_path=None):
    """Write one YAML file with every node's parameters, and return its path.

    The merge itself is nav_layout.merge_parameters; this function only reads the files,
    computes the zone points from decisions.yaml and writes the result to a temporary file.
    """
    docking = load_yaml(docking_path) if docking_path else None
    merged = merge_parameters(
        load_yaml(nav_path),
        load_yaml(collision_path),
        collision_zone_parameters(load_decisions()),
        maps_dir,
        docking,
    )
    handle, path = tempfile.mkstemp(prefix="amr_nav_", suffix=".yaml")
    with os.fdopen(handle, "w", encoding="utf-8") as out:
        yaml.safe_dump(merged, out, sort_keys=False)
    return path


def is_true(context, name):
    """true/false (also 1/0, yes/no, on/off); anything else stops the launch (nav_layout.parse_bool)."""
    return parse_bool(name, LaunchConfiguration(name).perform(context))


def launch_setup(context, *args, **kwargs):
    """Runs when the launch arguments are known, so the file paths can be resolved."""
    use_sim_time = is_true(context, "use_sim_time")
    use_docking = is_true(context, "use_docking")
    nav_path = LaunchConfiguration("params_file").perform(context)
    collision_path = LaunchConfiguration("collision_params_file").perform(context)
    docking_path = LaunchConfiguration("docking_params_file").perform(context) if use_docking else None
    maps_dir = os.path.join(get_package_share_directory(PKG_NAME), "maps")

    params = merged_parameter_file(nav_path, collision_path, maps_dir, docking_path)
    sim = {"use_sim_time": use_sim_time}

    return [
        Node(
            package=spec.package,
            executable=spec.executable,
            name=spec.name,
            output="screen",
            parameters=[params, sim],
            remappings=list(spec.remap),
        )
        for spec in node_specs(use_docking)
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
        DeclareLaunchArgument("use_docking", default_value="true",
                              description="true starts the docking server (opennav_docking) "
                                          "so the mission's dock step has a server"),
        DeclareLaunchArgument("docking_params_file",
                              default_value=os.path.join(config_dir, "docking.yaml"),
                              description="Docking server parameters: dock plugin and the charger pose"),
        OpaqueFunction(function=launch_setup),
    ])
