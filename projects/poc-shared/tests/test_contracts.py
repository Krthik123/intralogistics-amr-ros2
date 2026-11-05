"""Tests for the shared contracts and the learning coverage checker.

Run from the repository root:
    python3 -m pytest projects/poc-shared/tests/test_contracts.py -q
Needs pytest and PyYAML (pip install pytest pyyaml).
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

HERE = Path(__file__).resolve().parent
POC_SHARED = HERE.parent
REPO = HERE.parents[2]
CONTRACTS = POC_SHARED / "contracts"
CHECKER = POC_SHARED / "tools" / "check_learning_coverage.py"

sys.path.insert(0, str(CONTRACTS))
import poc1_types as t  # noqa: E402

EXPECTED_DECISIONS = {
    "p1_1_expert_approach_and_grasp_order",
    "p1_2_episodes_and_camera_views",
    "p1_3_success_threshold",
    "p1_4_real_frame_scoring",
    "p1_5_retry_rule",
    "p2_2_ekf_fuses",
    "p2_3_slow_and_stop_zones",
    "p2_4_mission_retry_rule",
    "p2_5_real_log",
    "p2_6_dashboard_robot_state",
    "j1_hand_off_order",
    "b6_bridge_and_dashboard",  # coder defaults added by card B6 (identity, ports, links)
    "b8_real_data_settings",  # coder defaults added by card B8 (real-data sources, VLM settings)
    "p1_6_smolvla_finetune",  # SmolVLA stretch settings added by card B12
}

CARD_SECTIONS = """
## 1. Purpose

Test fixture: one line of purpose.

## 2. Inputs and outputs

Input: 1 number. Output: 1 number.

## 3. Algorithm

1. Return the value. `omnisort/dummy.py:run_dummy`

## 4. Parameters and decisions

None.

## 5. What breaks

Nothing in the fixture.

## 6. Diagram

```mermaid
flowchart LR
    A[in] --> B[out]
```
"""


def test_contracts_import_and_names():
    assert t.JOINT_ORDER == (
        "shoulder_pan",
        "shoulder_lift",
        "elbow_flex",
        "wrist_flex",
        "wrist_roll",
        "gripper",
    )
    assert (t.IMAGE_HEIGHT_PX, t.IMAGE_WIDTH_PX, t.IMAGE_CHANNELS) == (240, 320, 3)
    assert t.CAMERA_NAMES == ("overhead", "wrist")
    assert t.DESTINATIONS == ("tray_a", "tray_b", "reject")
    assert set(t.OBSERVATION_KEYS) == {t.OBS_STATE, t.OBS_IMAGE_OVERHEAD, t.OBS_IMAGE_WRIST}
    assert t.part_id("red", 1) == "red_1"
    assert t.is_part_id("damaged_2")
    assert not t.is_part_id("green_1")
    assert not t.is_part_id("red_0")
    with pytest.raises(ValueError):
        t.part_id("green", 1)


def test_subtask_and_eval_metrics():
    task = t.SubTask.from_json({"pick": "red_1", "place": "tray_a"})
    assert task.to_json() == {"pick": "red_1", "place": "tray_a"}
    with pytest.raises(ValueError):
        t.SubTask(pick="red_1", place="shelf")
    with pytest.raises(ValueError):
        t.SubTask(pick="green_1", place="tray_a")

    metrics = t.EvalMetrics(
        trials=50,
        plan_success_rate=0.9,
        execution_success_rate=0.62,
        picks_per_hour=120.0,
        control_hz=30.0,
        interventions=3,
        mean_seconds_between_interventions=40.0,
    )
    assert metrics.to_json()["trials"] == 50
    with pytest.raises(ValueError):
        t.EvalMetrics(
            trials=1,
            plan_success_rate=1.5,
            execution_success_rate=0.5,
            picks_per_hour=1.0,
            control_hz=30.0,
            interventions=0,
            mean_seconds_between_interventions=None,
        )


def test_decisions_load():
    decisions = yaml.safe_load((CONTRACTS / "decisions.yaml").read_text(encoding="utf-8"))
    assert set(decisions) == EXPECTED_DECISIONS
    assert decisions["p1_3_success_threshold"]["min_success_rate"] == 0.6
    assert decisions["p2_3_slow_and_stop_zones"]["slow_distance_m"] == 1.5
    assert decisions["p2_3_slow_and_stop_zones"]["stop_distance_m"] == 0.5


def test_mqtt_topics():
    topics = json.loads((CONTRACTS / "mqtt_topics.json").read_text(encoding="utf-8"))
    names = set(topics["topics"])
    assert {"omnisort/order", "omnisort/state", "dashboard/metrics"} <= names
    for kind in ("order", "instantActions", "state", "connection"):
        assert f"uagv/v3/<manufacturer>/<serial>/{kind}" in names
    for name, spec in topics["topics"].items():
        assert {"publisher", "subscriber", "qos", "retain", "payload"} <= set(spec), name
        if name.startswith("uagv/v3/"):
            assert "3.0.0" in spec["payload"]["version"], name


def _make_poc(root: Path) -> Path:
    poc = root / "projects" / "poc1-omnisort-vla"
    (poc / "omnisort").mkdir(parents=True)
    (poc / "omnisort" / "dummy.py").write_text("def run_dummy():\n    return 1\n", encoding="utf-8")
    return poc


def _run_checker(root: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(CHECKER), "--root", str(root)],
        capture_output=True,
        text=True,
        check=False,
    )


def test_coverage_fails_without_card(tmp_path):
    _make_poc(tmp_path)
    result = _run_checker(tmp_path)
    assert result.returncode == 1
    assert "dummy.py" in result.stdout
    assert "no algorithm card" in result.stdout


def test_coverage_passes_with_card(tmp_path):
    poc = _make_poc(tmp_path)
    card = poc / "learn" / "algorithms" / "omnisort__dummy.py.md"
    card.parent.mkdir(parents=True)
    card.write_text("# Dummy card" + CARD_SECTIONS, encoding="utf-8")
    result = _run_checker(tmp_path)
    assert result.returncode == 0, result.stdout


def test_coverage_fails_on_bad_pointer(tmp_path):
    poc = _make_poc(tmp_path)
    card = poc / "learn" / "algorithms" / "omnisort__dummy.py.md"
    card.parent.mkdir(parents=True)
    card.write_text(
        "# Dummy card" + CARD_SECTIONS.replace("run_dummy", "run_missing"), encoding="utf-8"
    )
    result = _run_checker(tmp_path)
    assert result.returncode == 1
    assert "run_missing" in result.stdout


def test_coverage_fails_on_missing_section(tmp_path):
    poc = _make_poc(tmp_path)
    card = poc / "learn" / "algorithms" / "omnisort__dummy.py.md"
    card.parent.mkdir(parents=True)
    text = CARD_SECTIONS.replace("## 5. What breaks", "## 5. Failures")
    card.write_text("# Dummy card" + text, encoding="utf-8")
    result = _run_checker(tmp_path)
    assert result.returncode == 1
    assert "What breaks" in result.stdout


def test_coverage_passes_on_repo():
    result = _run_checker(REPO)
    assert result.returncode == 0, result.stdout
