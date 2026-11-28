"""SLAM launch: the EKF and slam_toolbox must follow the same use_sim_time argument (CodeRabbit, 2026-11-29).

Why: the EKF had a typed `use_sim_time: True` while slam_toolbox got the launch argument, so
`use_sim_time:=false` (a wall-clock replay) left the EKF waiting for /clock and the mapper without
odom -> base_link. ROS 2 launch is not installed on the PC, so this reads the file's syntax tree. No ROS.
Run from the repo root:
    python3 -m pytest projects/poc2-intralogistics-amr/tests/test_launch_clock.py -q
"""

from __future__ import annotations

import ast
from pathlib import Path

SLAM_LAUNCH = Path(__file__).resolve().parents[1] / "ros2_ws/src/amr_bringup/launch/slam.launch.py"


def _node_call(tree: ast.AST, executable: str) -> ast.Call:
    for call in ast.walk(tree):
        if isinstance(call, ast.Call) and getattr(call.func, "id", None) == "Node":
            if any(k.arg == "executable" and getattr(k.value, "value", None) == executable for k in call.keywords):
                return call
    raise AssertionError(f"no Node(executable={executable!r}) in {SLAM_LAUNCH.name}")


def _sim_time_value(node: ast.Call) -> ast.AST:
    params = next(k.value for k in node.keywords if k.arg == "parameters")
    for item in params.elts:
        if isinstance(item, ast.Dict):
            for key, value in zip(item.keys, item.values):
                if getattr(key, "value", None) == "use_sim_time":
                    return value
    raise AssertionError("the EKF sets no use_sim_time")


def _reads_the_argument(value: ast.AST) -> bool:
    return any(
        isinstance(n, ast.Call) and getattr(n.func, "id", None) == "LaunchConfiguration"
        and n.args and getattr(n.args[0], "value", None) == "use_sim_time"
        for n in ast.walk(value)
    )


def test_the_ekf_follows_the_use_sim_time_argument():
    tree = ast.parse(SLAM_LAUNCH.read_text(encoding="utf-8"))
    value = _sim_time_value(_node_call(tree, "ekf_node"))
    assert not isinstance(value, ast.Constant), "use_sim_time is typed in; it must come from the launch argument"
    assert _reads_the_argument(value)


def test_the_mapper_follows_the_same_argument():
    source = SLAM_LAUNCH.read_text(encoding="utf-8")
    assert '"use_sim_time": LaunchConfiguration("use_sim_time")' in source
    assert 'DeclareLaunchArgument("use_sim_time", default_value="true"' in source
