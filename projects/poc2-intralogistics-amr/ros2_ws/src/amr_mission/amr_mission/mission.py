"""ROS 2 mission node: runs pick_up -> drop_off -> dock through Nav2, with retries. A cycle that starts on
the charger (every cycle after a docked one) first undocks: undock -> pick_up -> drop_off -> dock.

Node parameters (pass with -p or from the launch file):
  mission_config   path to amr_mission/config/mission.yaml
  docking_config   path to amr_bringup/config/docking.yaml
  decisions_file   path to projects/poc-shared/contracts/decisions.yaml ('' = search upward)

The state machine lives in mission_logic.py. This file only sends goals to Nav2,
waits for results and carries out the actions the state machine returns.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import rclpy
import tf2_ros
from geometry_msgs.msg import PoseStamped
from nav2_simple_commander.robot_navigator import BasicNavigator, TaskResult
from rclpy.time import Time

from amr_mission.mission_logic import (
    GOAL_SEQUENCE,
    UNDOCK_FIRST,
    Mission,
    Outcome,
    Pose2D,
    find_decisions_file,
    load_dock_type,
    load_dock_xy,
    load_mission_config,
    load_mission_rules,
    pose_error_m,
    yaw_to_quaternion,
)

TASK_TO_OUTCOME = {
    TaskResult.SUCCEEDED: Outcome.SUCCEEDED,
    TaskResult.FAILED: Outcome.FAILED,
    TaskResult.CANCELED: Outcome.CANCELED,
    TaskResult.UNKNOWN: Outcome.UNKNOWN,
}
# Error codes from opennav_docking_msgs/action/DockRobot.action
DOCK_ERROR_NAMES = {
    0: "NONE",
    901: "DOCK_NOT_IN_DB",
    902: "DOCK_NOT_VALID",
    903: "FAILED_TO_STAGE",
    904: "FAILED_TO_DETECT_DOCK",
    905: "FAILED_TO_CONTROL",
    906: "FAILED_TO_CHARGE",
    999: "UNKNOWN",
}
POLL_SECONDS = 0.1
START_TF_WAIT_S = 15.0  # how long start-up waits for the robot's map pose
START_DOCKED_M = 0.3  # closer than this to the dock pose at start-up counts as parked on the charger


def make_pose(place: Pose2D, navigator: BasicNavigator) -> PoseStamped:
    """Build a PoseStamped in the map frame from a station's x, y and yaw."""
    msg = PoseStamped()
    msg.header.frame_id = "map"
    msg.header.stamp = navigator.get_clock().now().to_msg()
    msg.pose.position.x = place.x
    msg.pose.position.y = place.y
    qz, qw = yaw_to_quaternion(place.yaw)
    msg.pose.orientation.z = qz
    msg.pose.orientation.w = qw
    return msg


def wait_for_outcome(navigator: BasicNavigator) -> tuple[Outcome, int]:
    """Poll the running Nav2 task until it ends; return its outcome and the docking error code."""
    while not navigator.isTaskComplete():
        time.sleep(POLL_SECONDS)
    outcome = TASK_TO_OUTCOME[navigator.getResult()]
    error_code = 0
    if outcome is not Outcome.SUCCEEDED and navigator.result_future is not None:
        wrapper = navigator.result_future.result()
        # Only DockRobot results carry error_code; navigation results do not, so default to 0.
        error_code = int(getattr(getattr(wrapper, "result", None), "error_code", 0) or 0)
    return outcome, error_code


def measure_dock_error(
    navigator: BasicNavigator, tf_buffer: tf2_ros.Buffer, dock_xy: tuple[float, float]
) -> float | None:
    """Distance in metres from the robot's base to the dock's map position, or None if TF is missing."""
    try:
        transform = tf_buffer.lookup_transform("map", "base_link", Time())
    except tf2_ros.TransformException as error:
        navigator.get_logger().warn(f"cannot read robot pose, dock error not measured: {error}")
        return None
    position = transform.transform.translation
    return pose_error_m(position.x, position.y, dock_xy[0], dock_xy[1])


class MissionRunner:
    """Carries out the state machine's actions with Nav2 and logs what happened."""

    def __init__(
        self,
        navigator: BasicNavigator,
        config,
        rules,
        dock_xy: tuple[float, float],
        tf_buffer: tf2_ros.Buffer,
        dock_type: str,
    ) -> None:
        self.navigator = navigator
        self.config = config
        self.rules = rules
        self.dock_xy = dock_xy
        self.tf_buffer = tf_buffer
        self.dock_type = dock_type
        self.docked = False  # True after a cycle ends on the charger: the next cycle undocks first
        self.log = navigator.get_logger()

    def _send(self, goal: str) -> bool:
        """Send one goal to Nav2. False when Nav2 rejected it."""
        if goal == "dock":
            return self.navigator.dockRobotByID(self.config.dock_id)
        if goal == "undock":
            return self.navigator.undockRobot(self.dock_type)
        place = self.config.stations[goal]
        return self.navigator.goToPose(make_pose(place, self.navigator))

    def run_cycle(self, cycle: int) -> Mission:
        """Run one pick-up -> drop-off -> dock mission to the end and return its record."""
        mission = Mission(self.rules, goals=UNDOCK_FIRST if self.docked else GOAL_SEQUENCE)
        while mission.current_goal is not None:
            goal = mission.current_goal
            attempt = mission.attempt
            if self._send(goal):
                outcome, error_code = wait_for_outcome(self.navigator)
            else:
                outcome, error_code = Outcome.FAILED, 0
                self.log.error(f"cycle {cycle}: Nav2 rejected goal {goal}")
            action = mission.record(outcome, error_code)
            self.log.info(f"cycle {cycle}: {goal} attempt {attempt} -> {outcome.value}, action {action.value}")
            if goal == "dock":
                self._log_dock(cycle, attempt, outcome, error_code)
                self.docked = outcome is Outcome.SUCCEEDED
            elif goal == "undock" and outcome is Outcome.SUCCEEDED:
                self.docked = False
        return mission

    def _log_dock(self, cycle: int, attempt: int, outcome: Outcome, error_code: int) -> None:
        if outcome is not Outcome.SUCCEEDED:
            name = DOCK_ERROR_NAMES.get(error_code, "UNLISTED")
            self.log.error(
                f"cycle {cycle}: docking attempt {attempt} failed, error_code {error_code} ({name})"
            )
            return
        error_m = measure_dock_error(self.navigator, self.tf_buffer, self.dock_xy)
        if error_m is None:
            self.log.info(f"cycle {cycle}: docked, position error not measured")
        else:
            self.log.info(f"cycle {cycle}: docked, position error {error_m:.3f} m")


def main(argv=None) -> int:
    """Entry point (console script `mission`). Returns 0 when every cycle finished, 1 otherwise."""
    rclpy.init(args=argv)
    navigator = BasicNavigator()
    try:
        navigator.declare_parameter("mission_config", "")
        navigator.declare_parameter("docking_config", "")
        navigator.declare_parameter("decisions_file", "")
        config_path = Path(navigator.get_parameter("mission_config").value)
        docking_path = Path(navigator.get_parameter("docking_config").value)
        decisions_param = navigator.get_parameter("decisions_file").value
        decisions_path = Path(decisions_param) if decisions_param else find_decisions_file()

        config = load_mission_config(config_path)
        dock_xy = load_dock_xy(docking_path, config.dock_id)
        dock_type = load_dock_type(docking_path, config.dock_id)
        rules = load_mission_rules(decisions_path)
        navigator.get_logger().info(f"rules from {decisions_path}: {rules}")

        navigator.waitUntilNav2Active()
        tf_buffer = tf2_ros.Buffer()
        listener = tf2_ros.TransformListener(tf_buffer, navigator)  # keep a reference so it stays alive
        runner = MissionRunner(navigator, config, rules, dock_xy, tf_buffer, dock_type)
        # Started while parked on the charger (e.g. after an earlier run): undock first. TF needs a moment to fill.
        start_error = None
        deadline = time.monotonic() + START_TF_WAIT_S  # live 2026-12-03: 3 s was not enough for map -> base_link
        while time.monotonic() < deadline:
            rclpy.spin_once(navigator, timeout_sec=0.1)
            if tf_buffer.can_transform("map", "base_link", Time()):
                start_error = measure_dock_error(navigator, tf_buffer, dock_xy)
                break
        if start_error is None:  # unknown dock state: guessing "undocked" would send pick_up from the charger
            raise RuntimeError(f"no map -> base_link pose within {START_TF_WAIT_S} s; is localization running?")
        runner.docked = start_error < START_DOCKED_M
        navigator.get_logger().info(f"start: {start_error} m from the dock, docked = {runner.docked}")

        exit_code = 0
        for cycle in range(1, config.cycles + 1):
            mission = runner.run_cycle(cycle)
            navigator.get_logger().info("report " + json.dumps(mission.report()))
            if mission.state != "done":
                exit_code = 1
                break  # abort_and_report: stop the run and keep the report
        del listener
        return exit_code
    finally:
        navigator.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    raise SystemExit(main())
