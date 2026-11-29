"""ROS 2 entry point: runs the VDA 5050 bridge next to Nav2 on the robot (or in the Gazebo sim).

It reads the pose from /amcl_pose and the battery from /battery_state, sends each station of an order
to Nav2 one at a time with nav2_simple_commander, and reports back to the bridge core. Retries are not
here: the mission node (amr_mission) owns them. Not run on this PC yet: see PC_CHECKS.md, block B6.
"""

from __future__ import annotations

import math
import time
from typing import Any

import rclpy
from geometry_msgs.msg import PoseStamped, PoseWithCovarianceStamped, Quaternion
from nav2_simple_commander.robot_navigator import BasicNavigator, TaskResult
from sensor_msgs.msg import BatteryState

from . import package_version
from .bridge import VdaBridge
from .config import load_bridge_config
from .messages import NodeGoal
from .mqtt_link import MqttLink

POSE_TOPIC = "/amcl_pose"
BATTERY_TOPIC = "/battery_state"
POLL_S = 0.1  # seconds per loop: spin ROS once, then check Nav2 and the bridge queue
BATTERY_WARNING = "batteryUnknown"


def yaw_from_quaternion(orientation: Quaternion) -> float:
    """Heading (rotation about z) in radians from a quaternion."""
    siny = 2.0 * (orientation.w * orientation.z + orientation.x * orientation.y)
    cosy = 1.0 - 2.0 * (orientation.y * orientation.y + orientation.z * orientation.z)
    return math.atan2(siny, cosy)


def quaternion_from_yaw(theta: float) -> Quaternion:
    """Quaternion that turns the robot by theta radians about z."""
    quaternion = Quaternion()
    quaternion.z = math.sin(theta / 2.0)
    quaternion.w = math.cos(theta / 2.0)
    return quaternion


class AmrVdaNode:
    """Owns the Nav2 navigator (it is also the ROS node that subscribes) and the bridge."""

    def __init__(self, config: Any) -> None:
        self._config = config
        self._navigator = BasicNavigator("vda5050_bridge")
        self._active_node_id: str | None = None
        self._bridge = VdaBridge(config, publish=self._publish)
        self._link = MqttLink(
            config,
            on_message=self._bridge.handle_message,
            on_connected=self._bridge.announce_online,
            will_payload=self._bridge.connection_will(),
        )
        self._navigator.create_subscription(PoseWithCovarianceStamped, POSE_TOPIC, self._on_pose, 10)
        self._navigator.create_subscription(BatteryState, BATTERY_TOPIC, self._on_battery, 10)
        self._bridge.set_warning(BATTERY_WARNING, "no battery reading yet")

    def _publish(self, topic: str, payload: dict[str, Any], retain: bool) -> None:
        self._link.publish(topic, payload, retain)

    def _on_pose(self, msg: PoseWithCovarianceStamped) -> None:
        pose = msg.pose.pose
        self._bridge.on_pose(pose.position.x, pose.position.y, yaw_from_quaternion(pose.orientation), localized=True)

    def _on_battery(self, msg: BatteryState) -> None:
        if math.isnan(msg.percentage) or msg.percentage < 0.0:
            self._bridge.set_warning(BATTERY_WARNING, "battery driver reports no percentage")
            return
        charging = msg.power_supply_status == BatteryState.POWER_SUPPLY_STATUS_CHARGING
        self._bridge.on_battery(min(100.0, msg.percentage * 100.0), charging)
        self._bridge.set_warning(BATTERY_WARNING, None)

    def _goal_pose(self, goal: NodeGoal) -> PoseStamped:
        pose = PoseStamped()
        pose.header.frame_id = "map"
        pose.header.stamp = self._navigator.get_clock().now().to_msg()
        pose.pose.position.x = goal.x
        pose.pose.position.y = goal.y
        pose.pose.orientation = quaternion_from_yaw(goal.theta)
        return pose

    def _step(self) -> None:
        """One pass of the loop: cancel and pause requests first, then start the next goal or check the running one.

        After a pause the bridge hands the same station out again on stopPause, so the robot resumes it.
        """
        if self._bridge.take_cancel_request() or self._bridge.take_pause_request():
            self._navigator.cancelTask()
            self._active_node_id = None
            self._bridge.on_driving(False)
            return
        if self._active_node_id is None:
            goal = self._bridge.take_next_goal()
            if goal is not None:
                self._navigator.goToPose(self._goal_pose(goal))
                self._active_node_id = goal.node_id
                self._bridge.on_driving(True)
            return
        if self._navigator.isTaskComplete():
            node_id, self._active_node_id = self._active_node_id, None
            result = self._navigator.getResult()
            if result == TaskResult.SUCCEEDED:
                self._bridge.on_goal_reached(node_id)
            else:
                self._bridge.on_goal_failed(node_id, str(result))

    def run(self) -> None:
        self._link.start()
        next_publish = 0.0
        while rclpy.ok():
            rclpy.spin_once(self._navigator, timeout_sec=POLL_S)
            self._step()
            if time.monotonic() >= next_publish:
                self._bridge.publish_state()
                next_publish = time.monotonic() + self._config.state_interval_s

    def shutdown(self) -> None:
        self._link.stop(goodbye=self._bridge.connection_goodbye())
        self._navigator.destroy_node()


def main(args: list[str] | None = None) -> None:
    print(f"amr_vda5050 {package_version()} starting", flush=True)
    rclpy.init(args=args)
    node = AmrVdaNode(load_bridge_config())
    try:
        node.run()
    except KeyboardInterrupt:
        pass
    finally:
        node.shutdown()
        rclpy.shutdown()
