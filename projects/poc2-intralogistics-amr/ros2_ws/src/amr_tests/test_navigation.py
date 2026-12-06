"""Launch tests for the AMR navigation stack: spawn, localize, reach goals, stop for an obstacle.

These need the PC (Docker, Gazebo, ROS 2 Jazzy). They do not run in the cloud sandbox.
Start the simulator first, in its own terminal, then run the test:
    ros2 launch nav2_bringup tb4_simulation_launch.py headless:=True
    colcon test --packages-select amr_tests   (or: python3 -m pytest amr_tests/test_navigation.py)
The exact commands are in projects/poc2-intralogistics-amr/PC_CHECKS.md under "B11".
"""

from __future__ import annotations

import math
import os
import subprocess
import tempfile
import time
import unittest

import launch
import launch_testing
import launch_testing.actions
import launch_testing.asserts
import rclpy
from ament_index_python.packages import get_package_share_directory
from geometry_msgs.msg import PoseStamped, Twist
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from nav2_simple_commander.robot_navigator import BasicNavigator, TaskResult
from nav_msgs.msg import Odometry
from rclpy.node import Node
from sensor_msgs.msg import LaserScan
from tf2_ros import Buffer, TransformListener

WORLD = os.environ.get("AMR_WORLD", "plant")  # the Gazebo world name from the simulator
GOAL_TIMEOUT_S = 120.0
SLOW_RATIO = 0.4  # must match slowdown_ratio in config/collision_monitor.yaml

# Ten poses (x, y, yaw) in map metres that the test drives to in order, across the plant hall (worlds/plant.sdf),
# with the two walking people and the forklift moving: run 10/10 on the PC on 2026-12-02 (plant v2).
# Map frame = world frame (maps/plant.yaml, known-pose map; the robot spawns at the origin).
# West main aisle, rack aisle, cnc_1 pick, south middle, between the assembly lines, press pick, east area,
# north of the conveyor, the charging bay, home. The last goal faces east so the box test drops its box ahead.
GOALS = [
    (-10.0, 3.0, 0.0), (-11.5, -3.0, 0.0), (-4.0, 4.4, 1.5708), (0.0, -4.0, 0.0), (10.5, -3.25, 0.0),
    (4.0, 4.4, 1.5708), (12.0, 0.5, 0.0), (-2.0, 0.0, 3.1416), (-13.0, 5.0, 1.5708), (0.0, 0.0, 0.0),
]

BOX_SDF = """<?xml version="1.0"?>
<sdf version="1.9">
  <model name="{name}">
    <static>true</static>
    <pose>{x} {y} 0.25 0 0 0</pose>
    <link name="link">
      <collision name="c"><geometry><box><size>0.5 0.5 0.5</size></box></geometry></collision>
      <visual name="v"><geometry><box><size>0.5 0.5 0.5</size></box></geometry></visual>
    </link>
  </model>
</sdf>
"""


def generate_test_description():
    """Start the navigation stack. The simulator is started by hand (see the module docstring)."""
    nav = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(get_package_share_directory("amr_bringup"), "launch", "nav.launch.py")
        ),
        launch_arguments={"use_sim_time": "true"}.items(),
    )
    return launch.LaunchDescription([nav, launch_testing.actions.ReadyToTest()]), {}


class Recorder(Node):
    """A small node that keeps the latest scan and odometry, and the speeds it saw."""

    def __init__(self):
        super().__init__("nav_test_recorder")
        self.scan = None
        self.odom = None
        self.cmd_speeds: list[float] = []
        self.create_subscription(LaserScan, "scan", self._on_scan, 10)
        self.create_subscription(Odometry, "odom", self._on_odom, 10)
        self.create_subscription(Twist, "cmd_vel", self._on_cmd, 10)
        self.cmd_pub = self.create_publisher(Twist, "cmd_vel_smoothed", 10)
        self.tf_buffer = Buffer()
        self.tf_listener = TransformListener(self.tf_buffer, self)

    def _on_scan(self, msg):
        self.scan = msg

    def _on_odom(self, msg):
        self.odom = msg

    def _on_cmd(self, msg):
        self.cmd_speeds.append(msg.linear.x)

    def spin_for(self, seconds, until=None):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            rclpy.spin_once(self, timeout_sec=0.05)
            if until and until():
                return True
        return bool(until and until())


def pose(navigator, x, y, yaw):
    msg = PoseStamped()
    msg.header.frame_id = "map"
    msg.header.stamp = navigator.get_clock().now().to_msg()
    msg.pose.position.x = float(x)
    msg.pose.position.y = float(y)
    msg.pose.orientation.z = math.sin(yaw / 2.0)
    msg.pose.orientation.w = math.cos(yaw / 2.0)
    return msg


class TestNavigation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rclpy.init()
        cls.recorder = Recorder()
        cls.navigator = BasicNavigator()

    @classmethod
    def tearDownClass(cls):
        cls.navigator.destroy_node()
        cls.recorder.destroy_node()
        rclpy.shutdown()

    def test_spawn_scan_and_odometry(self):
        """The robot exists: lidar scans and odometry both arrive within 90 seconds."""
        ok = self.recorder.spin_for(90.0, until=lambda: self.recorder.scan and self.recorder.odom)
        self.assertTrue(ok, "no /scan or /odom message within 90 s: is the simulator running?")

    def test_localize_map_to_base_link(self):
        """A map -> base_link transform exists. AMCL or SLAM from block P2-2 must be running."""
        def has_transform():
            return self.recorder.tf_buffer.can_transform("map", "base_link", rclpy.time.Time())

        ok = self.recorder.spin_for(60.0, until=has_transform)
        self.assertTrue(ok, "no map -> base_link transform: start localization (block P2-2) first")

    def test_reach_ten_goals(self):
        """Ten goals in a row, each reached within 120 seconds: the 10/10 gate."""
        self.navigator.waitUntilNav2Active()
        reached = 0
        for x, y, yaw in GOALS:
            self.navigator.goToPose(pose(self.navigator, x, y, yaw))
            deadline = time.monotonic() + GOAL_TIMEOUT_S
            while not self.navigator.isTaskComplete() and time.monotonic() < deadline:
                time.sleep(0.2)
            if self.navigator.getResult() == TaskResult.SUCCEEDED:
                reached += 1
            else:
                self.navigator.cancelTask()
        self.assertEqual(reached, len(GOALS), f"only {reached} of {len(GOALS)} goals reached")

    def test_stop_for_obstacle(self):
        """A box dropped in the path: the robot slows inside 1.5 m and stops inside 0.5 m.

        Gazebo actors do not collide, so the box is a static model that the lidar sees.
        The speeds on cmd_vel (after the Collision Monitor) must show a slowed value and a zero.
        """
        box_path = os.path.join(tempfile.mkdtemp(prefix="amr_box_"), "box.sdf")
        with open(box_path, "w", encoding="utf-8") as handle:
            handle.write(BOX_SDF.format(name="test_box", x=2.0, y=0.0))
        subprocess.run(
            ["ros2", "run", "ros_gz_sim", "create", "-world", WORLD, "-file", box_path,
             "-name", "test_box"],
            check=True, timeout=60,
        )
        self.recorder.cmd_speeds.clear()
        end = time.monotonic() + 40.0
        while time.monotonic() < end:
            cmd = Twist()
            cmd.linear.x = 0.3
            self.recorder.cmd_pub.publish(cmd)
            self.recorder.spin_for(0.1)
        slowed = [v for v in self.recorder.cmd_speeds if 0.0 < v <= 0.3 * SLOW_RATIO + 0.02]
        stopped = [v for v in self.recorder.cmd_speeds if abs(v) < 1e-6]
        self.assertTrue(slowed, "no slowed speed seen: the slow zone did not act")
        self.assertTrue(stopped, "no zero speed seen: the stop zone did not act")


# launch_testing's post_shutdown_test decorates a TestCase class, never a function: on a function it raises
# "postcondition_test should decorate test classes" when the file loads (launch_testing/decorator.py). Pattern from
# the official example /opt/ros/jazzy/share/launch_testing/examples/good_proc_launch_test.py.
@launch_testing.post_shutdown_test()
class TestAfterShutdown(unittest.TestCase):
    def test_exit_codes(self, proc_info):
        launch_testing.asserts.assertExitCodes(proc_info)
