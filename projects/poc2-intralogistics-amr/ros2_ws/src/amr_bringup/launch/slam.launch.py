"""Build a map while driving: the EKF (odom -> base_link) plus slam_toolbox in online async mode, on simulated time."""

import importlib.util
import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def _localize_module():
    """Load localize.launch.py from this folder, to reuse its EKF parameter rules (one source of truth)."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "localize.launch.py")
    spec = importlib.util.spec_from_file_location("amr_localize_launch", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def generate_launch_description():
    slam_toolbox = get_package_share_directory("slam_toolbox")
    bringup = get_package_share_directory("amr_bringup")
    localize = _localize_module()
    decisions_path = os.environ.get("POC_DECISIONS", localize.DEFAULT_DECISIONS)
    ekf_params = localize.ekf_parameters_for_decisions(
        os.path.join(bringup, "config", "ekf.yaml"), localize.load_decisions(decisions_path)
    )

    # Gazebo's diff-drive TF is not bridged, so the EKF is the only source of odom -> base_link.
    # slam_toolbox needs that transform; without it every scan is dropped ("queue is full").
    ekf = Node(
        package="robot_localization",
        executable="ekf_node",
        name="ekf_filter_node",
        output="screen",
        # Same clock as the mapper below: a typed True here while slam_toolbox got use_sim_time:=false made the
        # EKF wait for /clock and stamp odom -> base_link on a different clock (CodeRabbit, 2026-11-29).
        parameters=[ekf_params, {"use_sim_time": ParameterValue(LaunchConfiguration("use_sim_time"), value_type=bool)}],
    )

    slam = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(slam_toolbox, "launch", "online_async_launch.py")
        ),
        launch_arguments={
            "use_sim_time": LaunchConfiguration("use_sim_time"),
            # Stock settings with base_frame = base_link (see the comment at the top of config/slam.yaml).
            "slam_params_file": os.path.join(bringup, "config", "slam.yaml"),
        }.items(),
    )

    return LaunchDescription([
        DeclareLaunchArgument("use_sim_time", default_value="true",
                              description="true uses the /clock topic from Gazebo"),
        ekf,
        slam,
    ])
