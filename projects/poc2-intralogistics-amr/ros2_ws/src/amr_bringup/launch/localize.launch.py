"""Localize on a saved map: AMCL (particle filter) on the map, plus the EKF that fuses wheel odometry and IMU."""

import os

import yaml
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node

# Where the decisions file sits inside the container (compose mounts projects/poc-shared/contracts there).
DEFAULT_DECISIONS = "/contracts/decisions.yaml"
ALLOWED_FUSES = ("wheel_odometry", "imu")
CONFIG_LENGTH = 15  # x, y, z, roll, pitch, yaw, vx, vy, vz, vroll, vpitch, vyaw, ax, ay, az


def load_decisions(path):
    """Read decisions.yaml into a dict. The file is plain YAML written by Karthik through the Tutor."""
    with open(path, encoding="utf-8") as handle:
        return yaml.safe_load(handle)


def ekf_parameters_for_decisions(ekf_yaml, decisions):
    """Return the EKF parameters with each sensor that is not in p2_2_ekf_fuses switched off."""
    with open(ekf_yaml, encoding="utf-8") as handle:
        params = yaml.safe_load(handle)["ekf_filter_node"]["ros__parameters"]

    fuses = decisions["p2_2_ekf_fuses"]
    unknown = [name for name in fuses if name not in ALLOWED_FUSES]
    if unknown:
        raise ValueError(f"p2_2_ekf_fuses has unknown sensor(s): {unknown}")
    if not fuses:
        raise ValueError("p2_2_ekf_fuses must list at least one sensor")

    # An all-false config row tells the EKF to ignore that sensor, without changing the topic names.
    if "wheel_odometry" not in fuses:
        params["odom0_config"] = [False] * CONFIG_LENGTH
    if "imu" not in fuses:
        params["imu0_config"] = [False] * CONFIG_LENGTH
    return params


def generate_launch_description():
    bringup = get_package_share_directory("amr_bringup")
    nav2 = get_package_share_directory("nav2_bringup")
    ekf_yaml = os.path.join(bringup, "config", "ekf.yaml")
    decisions_path = os.environ.get("POC_DECISIONS", DEFAULT_DECISIONS)
    ekf_params = ekf_parameters_for_decisions(ekf_yaml, load_decisions(decisions_path))

    ekf = Node(
        package="robot_localization",
        executable="ekf_node",
        name="ekf_filter_node",
        output="screen",
        parameters=[ekf_params, {"use_sim_time": True}],
    )

    # Nav2's localization bundle: map_server (serves the saved map) and amcl (particle filter on it).
    localization = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(nav2, "launch", "localization_launch.py")
        ),
        launch_arguments={
            "map": LaunchConfiguration("map"),
            "use_sim_time": "true",
            "autostart": "true",
            # Own AMCL settings: Nav2's stock file expects a base_footprint frame this robot does not have.
            "params_file": os.path.join(bringup, "config", "amcl.yaml"),
        }.items(),
    )

    return LaunchDescription([
        DeclareLaunchArgument(
            "map",
            default_value="/ros2_ws/src/amr_bringup/maps/warehouse.yaml",
            description="map YAML saved in block P2-2 (ros2 run nav2_map_server map_saver_cli)",
        ),
        ekf,
        localization,
    ])
