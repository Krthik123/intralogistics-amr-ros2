"""Tests for the mission state machine, with fake Nav2 results. No ROS is needed.

Run from anywhere:
    python3 -m pytest projects/poc2-intralogistics-amr/ros2_ws/src/amr_mission/test -q
Needs pytest and PyYAML (pip install pytest pyyaml).
"""

from __future__ import annotations

import math
import os
import sys
from pathlib import Path

import pytest
import yaml

HERE = Path(__file__).resolve().parent
PACKAGE_ROOT = HERE.parent
# In the repo this test sits 5 folders below the root. Inside the Docker container only ros2_ws is
# mounted (fewer parents), and docker-compose passes the decisions file as POC_DECISIONS instead.
REPO = HERE.parents[5] if len(HERE.parents) > 5 else None
sys.path.insert(0, str(PACKAGE_ROOT))

from amr_mission import mission_logic as ml  # noqa: E402
from amr_mission.mission_logic import Action, Mission, MissionRules, Outcome  # noqa: E402

REPO_DECISIONS = REPO / "projects" / "poc-shared" / "contracts" / "decisions.yaml" if REPO else None
IN_REPO = REPO_DECISIONS is not None and REPO_DECISIONS.is_file()
DECISIONS = REPO_DECISIONS if IN_REPO else Path(os.environ.get("POC_DECISIONS", "/contracts/decisions.yaml"))
DOCKING = PACKAGE_ROOT.parent / "amr_bringup" / "config" / "docking.yaml"
ABORT_RULES = MissionRules(max_retries=2, after_last_retry="abort_and_report")
SKIP_RULES = MissionRules(max_retries=2, after_last_retry="skip_station")

OK = (Outcome.SUCCEEDED, 0)


def fail(code: int = 0) -> tuple[Outcome, int]:
    return (Outcome.FAILED, code)


def drive(mission: Mission, script: list[tuple[Outcome, int]]) -> list[str]:
    """Play the role of Nav2: answer each goal the mission sends with the next scripted result.

    Returns the goals sent, in order, including retries.
    """
    sent: list[str] = []
    results = list(script)
    while mission.current_goal is not None:
        if not results:
            raise AssertionError("script ran out before the mission finished")
        sent.append(mission.current_goal)
        outcome, error_code = results.pop(0)
        mission.record(outcome, error_code)
    return sent


def test_happy_path_visits_every_goal_in_order():
    mission = Mission(ABORT_RULES)
    sent = drive(mission, [OK, OK, OK])
    assert sent == ["pick_up", "drop_off", "dock"]
    assert mission.state == "done"
    assert mission.completed == ["pick_up", "drop_off", "dock"]
    assert mission.skipped == []


def test_two_retries_then_success_on_the_same_goal():
    mission = Mission(ABORT_RULES)
    sent = drive(mission, [fail(), fail(), OK, OK, OK])
    assert sent == ["pick_up", "pick_up", "pick_up", "drop_off", "dock"]
    assert mission.state == "done"
    assert [e.attempt for e in mission.events[:3]] == [1, 2, 3]


def test_retry_budget_resets_for_the_next_goal():
    # pick_up uses one retry, drop_off uses one retry: with a shared budget of 2 this still passes,
    # but a budget that never resets would fail on the third goal if it failed twice.
    mission = Mission(ABORT_RULES)
    sent = drive(mission, [fail(), OK, fail(), fail(), OK, OK])
    assert sent.count("drop_off") == 3
    assert mission.state == "done"


def test_abort_after_last_retry_when_rule_is_abort_and_report():
    mission = Mission(ABORT_RULES)
    action = None
    for _ in range(3):
        action = mission.record(*fail())
    assert action is Action.ABORT
    assert mission.state == "failed"
    assert mission.current_goal is None
    assert len(mission.events) == 3  # first try plus two retries, then stop


def test_skip_station_rule_moves_on_and_marks_the_goal_skipped():
    mission = Mission(SKIP_RULES)
    sent = drive(mission, [OK, fail(), fail(), fail(), OK])
    assert sent == ["pick_up", "drop_off", "drop_off", "drop_off", "dock"]
    assert mission.skipped == ["drop_off"]
    assert mission.state == "done"
    assert mission.completed == ["pick_up", "dock"]


def test_skipping_the_dock_finishes_the_mission_as_done_with_dock_listed_as_skipped():
    mission = Mission(SKIP_RULES)
    drive(mission, [OK, OK, fail(906), fail(906), fail(906)])
    assert mission.state == "done"
    assert mission.skipped == ["dock"]


def test_docking_failure_is_logged_with_its_error_code():
    mission = Mission(ABORT_RULES)
    drive(mission, [OK, OK, fail(906), fail(905), fail(906)])
    report = mission.report()
    assert report["state"] == "failed"
    assert [e["error_code"] for e in report["dock_errors"]] == [906, 905, 906]
    assert all(e["goal"] == "dock" for e in report["dock_errors"])
    assert [e["attempt"] for e in report["dock_errors"]] == [1, 2, 3]


def test_canceled_goal_stops_at_once_without_retry():
    mission = Mission(ABORT_RULES)
    action = mission.record(Outcome.CANCELED)
    assert action is Action.ABORT
    assert mission.state == "failed"
    assert len(mission.events) == 1


def test_unknown_outcome_counts_as_a_failure_and_uses_the_retry_rule():
    mission = Mission(ABORT_RULES)
    assert mission.record(Outcome.UNKNOWN) is Action.RETRY
    assert mission.attempt == 2


def test_zero_retries_means_one_attempt_only():
    mission = Mission(MissionRules(max_retries=0, after_last_retry="abort_and_report"))
    assert mission.record(*fail()) is Action.ABORT
    assert len(mission.events) == 1


def test_recording_after_the_mission_ended_is_an_error():
    mission = Mission(ABORT_RULES)
    drive(mission, [OK, OK, OK])
    with pytest.raises(RuntimeError):
        mission.record(*OK)


def test_bad_after_last_retry_value_is_rejected():
    with pytest.raises(ValueError):
        MissionRules(max_retries=2, after_last_retry="shrug")


def test_negative_retry_count_is_rejected():
    with pytest.raises(ValueError):
        MissionRules(max_retries=-1, after_last_retry="abort_and_report")


def test_retry_rule_is_read_from_the_shared_decisions_file():
    rules = ml.load_mission_rules(DECISIONS)
    assert rules.max_retries == 2
    assert rules.after_last_retry == "abort_and_report"


@pytest.mark.skipif(not IN_REPO, reason="needs the repo layout above this folder; the container mounts only ros2_ws")
def test_find_decisions_file_searches_upward_from_a_folder():
    assert ml.find_decisions_file(HERE) == DECISIONS


def test_poc_decisions_variable_wins_when_no_folder_is_given(tmp_path, monkeypatch):
    target = tmp_path / "decisions.yaml"
    monkeypatch.setenv("POC_DECISIONS", str(target))
    assert ml.find_decisions_file() == target
    # An explicit start folder still means an upward search from that folder.
    with pytest.raises(FileNotFoundError):
        ml.find_decisions_file(tmp_path / "empty")


def test_missing_decisions_file_gives_a_clear_error(tmp_path):
    with pytest.raises(FileNotFoundError):
        ml.find_decisions_file(tmp_path)


def test_mission_config_loads_and_rejects_zero_cycles(tmp_path):
    good = tmp_path / "mission.yaml"
    good.write_text(
        yaml.safe_dump(
            {
                "dock_id": "charger_1",
                "cycles": 5,
                "stations": {
                    "pick_up": {"x": 1.0, "y": 0.0, "yaw": 0.0},
                    "drop_off": {"x": -1.0, "y": 2.0, "yaw": 1.5},
                },
            }
        ),
        encoding="utf-8",
    )
    config = ml.load_mission_config(good)
    assert config.dock_id == "charger_1"
    assert config.cycles == 5
    assert config.stations["drop_off"].y == 2.0

    bad = tmp_path / "zero.yaml"
    data = yaml.safe_load(good.read_text(encoding="utf-8"))
    data["cycles"] = 0
    bad.write_text(yaml.safe_dump(data), encoding="utf-8")
    with pytest.raises(ValueError):
        ml.load_mission_config(bad)


def test_dock_position_is_read_from_docking_yaml():
    x, y = ml.load_dock_xy(DOCKING, "charger_1")
    assert isinstance(x, float) and isinstance(y, float)


def test_unknown_dock_id_is_rejected():
    with pytest.raises(ValueError):
        ml.load_dock_xy(DOCKING, "no_such_dock")


def test_position_error_is_straight_line_distance():
    assert ml.pose_error_m(0.0, 0.0, 3.0, 4.0) == pytest.approx(5.0)
    assert ml.pose_error_m(1.0, 1.0, 1.0, 1.0) == 0.0


def test_yaw_to_quaternion_identity_and_quarter_turn():
    qz, qw = ml.yaw_to_quaternion(0.0)
    assert (qz, qw) == pytest.approx((0.0, 1.0))
    qz, qw = ml.yaw_to_quaternion(math.pi / 2)
    assert qz == pytest.approx(math.sin(math.pi / 4))
    assert qw == pytest.approx(math.cos(math.pi / 4))
    assert qz * qz + qw * qw == pytest.approx(1.0)


def test_report_lists_every_attempt_in_order():
    mission = Mission(SKIP_RULES)
    drive(mission, [fail(), OK, OK, OK])
    report = mission.report()
    assert [(a["goal"], a["attempt"], a["outcome"]) for a in report["attempts"]] == [
        ("pick_up", 1, "failed"),
        ("pick_up", 2, "succeeded"),
        ("drop_off", 1, "succeeded"),
        ("dock", 1, "succeeded"),
    ]
    assert report["dock_errors"] == []
    assert report["state"] == "done"


def test_undock_first_runs_undock_then_the_normal_cycle():
    from amr_mission.mission_logic import GOAL_SEQUENCE, UNDOCK_FIRST

    assert UNDOCK_FIRST == ("undock", *GOAL_SEQUENCE)
    mission = Mission(MissionRules(max_retries=1, after_last_retry="abort_and_report"), goals=UNDOCK_FIRST)
    assert mission.current_goal == "undock"
    assert mission.record(Outcome.FAILED) is Action.RETRY  # undock follows the same retry rule
    assert mission.record(Outcome.SUCCEEDED) is Action.NEXT and mission.current_goal == "pick_up"


def test_load_dock_type_reads_the_plugin_type_of_the_dock():
    from amr_mission.mission_logic import load_dock_type

    docking = Path(__file__).resolve().parents[2] / "amr_bringup" / "config" / "docking.yaml"
    assert load_dock_type(docking, "charger_1") == "simple_charging_dock"
    with pytest.raises(ValueError):
        load_dock_type(docking, "no_such_dock")


def test_a_failed_undock_aborts_even_when_the_rule_skips_stations():
    from amr_mission.mission_logic import UNDOCK_FIRST

    mission = Mission(MissionRules(max_retries=0, after_last_retry="skip_station"), goals=UNDOCK_FIRST)
    assert mission.record(Outcome.FAILED) is Action.ABORT
    assert mission.state == "failed" and mission.skipped == []
