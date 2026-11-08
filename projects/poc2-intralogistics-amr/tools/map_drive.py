"""Drive the AMR through waypoints for mapping (block P2-2), closed loop on the EKF's /odometry/filtered.

Run inside the POC2 container while the sim and slam.launch.py run:
    docker cp tools/map_drive.py "$SIM":/tmp/ && docker exec "$SIM" bash -c "source /opt/ros/jazzy/setup.bash && python3 /tmp/map_drive.py"

Waypoints are in the odom frame: the robot spawns at world (0, -4) facing +x, so odom (x, y) = world (x, y + 4).
Turns are slow (0.3 rad/s) because fast spins break slam_toolbox's scan matching.
"""

import math
import sys

import rclpy
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from rclpy.node import Node

# South aisle east, back west, through the gap at world x = 1 to the centre aisle (world y = 0), east, west, home.
WAYPOINTS = [(6.0, 0.0), (-6.5, 0.0), (1.0, 0.0), (1.0, 4.0), (6.0, 4.0), (-6.5, 4.0), (1.0, 4.0), (1.0, 0.0), (0.0, 0.0)]
LINEAR = 0.25     # m/s
ANGULAR = 0.3     # rad/s, max turn rate
REACHED = 0.15    # m
HEADING_OK = 0.08  # rad: turn in place until the heading error is below this


class MapDrive(Node):
    def __init__(self):
        super().__init__("map_drive")
        self.pose = None
        self.create_subscription(Odometry, "/odometry/filtered", self.on_odom, 10)
        self.cmd = self.create_publisher(Twist, "/cmd_vel", 10)

    def on_odom(self, msg):
        p = msg.pose.pose
        yaw = 2.0 * math.atan2(p.orientation.z, p.orientation.w)
        self.pose = (p.position.x, p.position.y, yaw)

    def step(self, goal):
        """Publish one command towards goal; return True when it is reached."""
        x, y, yaw = self.pose
        dx, dy = goal[0] - x, goal[1] - y
        dist = math.hypot(dx, dy)
        twist = Twist()
        if dist < REACHED:
            self.cmd.publish(twist)
            return True
        err = math.atan2(math.sin(math.atan2(dy, dx) - yaw), math.cos(math.atan2(dy, dx) - yaw))
        twist.angular.z = max(-ANGULAR, min(ANGULAR, 1.5 * err))
        if abs(err) < HEADING_OK or (abs(err) < 0.4 and dist > 0.5):
            twist.linear.x = min(LINEAR, 0.6 * dist)
        self.cmd.publish(twist)
        return False


def main():
    rclpy.init()
    node = MapDrive()
    while node.pose is None:
        rclpy.spin_once(node, timeout_sec=0.5)
    for goal in WAYPOINTS:
        print(f"to {goal}", flush=True)
        while rclpy.ok():
            rclpy.spin_once(node, timeout_sec=0.05)
            if node.step(goal):
                break
    node.cmd.publish(Twist())
    print(f"done at {node.pose}", flush=True)
    node.destroy_node()
    rclpy.shutdown()
    return 0


if __name__ == "__main__":
    sys.exit(main())
