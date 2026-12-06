"""The sim-file check reads the bridged topics from sim.launch.py (CI failure, 2026-12-03).

Why: the check kept its own copy of the bridged topics, {"/scan", "/imu"}. The plant v2 robot added a rear
lidar on /scan_rear and sim.launch.py bridged it, but the copy was not updated, so `make check` failed in CI
although the bridge was right. No ROS, no simulator.
Run from the repo root:
    python3 -m pytest projects/poc2-intralogistics-amr/tests/test_check_sim_files.py -q
"""

from __future__ import annotations

import importlib.util
import xml.etree.ElementTree as ET
from pathlib import Path

TOOL = Path(__file__).resolve().parents[1] / "tools" / "check_sim_files.py"
_spec = importlib.util.spec_from_file_location("check_sim_files", TOOL)
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)


def test_reads_the_rear_lidar_and_the_other_sensors_from_the_launch_file():
    assert {"/scan", "/scan_rear", "/imu"} <= check.bridged_sensor_topics(check.SIM_LAUNCH)


def test_a_ros_to_gazebo_bridge_does_not_count(tmp_path):
    launch = tmp_path / "sim.launch.py"
    launch.write_text('args = ["/cmd_vel@geometry_msgs/msg/Twist]gz.msgs.Twist",\n'
                      '        "/scan@sensor_msgs/msg/LaserScan[gz.msgs.LaserScan"]\n')
    assert check.bridged_sensor_topics(launch) == {"/scan"}



def test_a_commented_out_bridge_does_not_count(tmp_path):
    launch = tmp_path / "sim.launch.py"
    launch.write_text('args = [\n'
                      '    # "/scan_rear@sensor_msgs/msg/LaserScan[gz.msgs.LaserScan",\n'
                      '    "/scan@sensor_msgs/msg/LaserScan[gz.msgs.LaserScan"]\n')
    assert check.bridged_sensor_topics(launch) == {"/scan"}

def test_an_unbridged_sensor_is_reported():
    root = ET.fromstring('<sdf><model><link><sensor name="cam"><topic>/camera</topic><noise/></sensor>'
                         '</link></model></sdf>')
    assert check.check_sensor_noise(root, {"/scan"}) == ["sensor cam: topic '/camera' is not bridged by sim.launch.py"]


def test_the_robot_model_and_world_pass():
    assert check.check_sdf_files() == []
