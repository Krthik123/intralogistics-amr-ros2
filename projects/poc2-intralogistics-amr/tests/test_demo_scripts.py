"""Tests for tools/demo.sh and tools/record_demo_video.sh, in --dry-run only (nothing is started).

Checks the order of the commands and that every command that starts ROS or Gazebo carries
ROS_DOMAIN_ID and GZ_PARTITION, so two demos (or a demo and `make sim`) cannot cross-talk.
Run from the repo root:
    python3 -m pytest projects/poc2-intralogistics-amr/tests/test_demo_scripts.py -q
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

POC2 = Path(__file__).resolve().parents[1]
DEMO = POC2 / "tools" / "demo.sh"
RECORD = POC2 / "tools" / "record_demo_video.sh"


def _run(script: Path, *args: str, **env: str) -> subprocess.CompletedProcess:
    full_env = {k: v for k, v in os.environ.items() if k not in ("ROS_DOMAIN_ID", "GZ_PARTITION")}
    full_env.update(env)
    return subprocess.run(["bash", str(script), *args], capture_output=True, text=True, env=full_env, timeout=30)


def _commands(output: str) -> list[str]:
    """The printed commands, with the shell quoting of spaces and symbols undone for easy matching."""
    cmds = [line.strip()[2:] for line in output.splitlines() if line.strip().startswith("+ ")]
    return [cmd.replace("\\", "") for cmd in cmds]


@pytest.mark.parametrize("script", [DEMO, RECORD])
def test_scripts_parse(script):
    assert subprocess.run(["bash", "-n", str(script)]).returncode == 0


def test_dry_run_prints_the_steps_in_order():
    result = _run(DEMO, "--dry-run")
    assert result.returncode == 0, result.stderr
    cmds = _commands(result.stdout)
    order = ["colcon build", "xhost +local:docker", "up -d broker", "vda_bridge", "uvicorn dashboard.app:app",
             "docker stop poc2-stack-poc2-demo", "xhost -local:docker"]
    positions = [next(i for i, c in enumerate(cmds) if needle in c) for needle in order]
    assert positions == sorted(positions), cmds


def test_stack_starts_sim_then_localize_then_nav_then_bridge():
    stack = next(c for c in _commands(_run(DEMO, "--dry-run").stdout) if "vda_bridge" in c)
    steps = ["sim.launch.py", "localize.launch.py", "nav.launch.py", "vda_bridge"]
    positions = [stack.index(step) for step in steps]
    assert positions == sorted(positions)


def test_every_container_run_carries_both_isolation_variables():
    cmds = _commands(_run(DEMO, "--dry-run", ROS_DOMAIN_ID="43", GZ_PARTITION="poc2-b").stdout)
    container_runs = [c for c in cmds if " run " in f" {c} " and "docker compose" in c]
    assert len(container_runs) == 2  # the build and the stack
    for cmd in container_runs:
        assert "ROS_DOMAIN_ID=43" in cmd and "GZ_PARTITION=poc2-b" in cmd, cmd
        # set twice: as a container variable and again inside the shell, before any ros2 command
        assert cmd.count("ROS_DOMAIN_ID=43") == 2, cmd


def test_default_ids_differ_from_an_unset_run():
    out = _run(DEMO, "--dry-run").stdout
    assert "ROS_DOMAIN_ID=42" in out and "GZ_PARTITION=poc2-demo" in out  # unset ROS means domain 0


@pytest.mark.parametrize("env, message", [
    ({"ROS_DOMAIN_ID": "150"}, "0 to 101"),
    ({"ROS_DOMAIN_ID": "x"}, "0 to 101"),
    ({"GZ_PARTITION": "a b"}, "letters, digits"),
])
def test_bad_ids_are_refused(env, message):
    result = _run(DEMO, "--dry-run", **env)
    assert result.returncode == 2
    assert message in result.stderr


def test_record_dry_run_includes_the_demo_and_sends_the_mission_stations():
    result = _run(RECORD, "--dry-run")
    assert result.returncode == 0, result.stderr
    cmds = _commands(result.stdout)
    joined = "\n".join(cmds)
    assert "uvicorn dashboard.app:app" in joined  # the nested demo sequence
    ffmpeg = next(i for i, c in enumerate(cmds) if c.startswith("ffmpeg"))
    order = next(i for i, c in enumerate(cmds) if "/api/amr/orders" in c)
    assert ffmpeg < order
    assert "x11grab" in cmds[ffmpeg]
    assert '"x": 2.0' in cmds[order] and '"x": -2.0' in cmds[order]


def test_record_factory_flag_sends_the_factory_mission():
    # Backlog Q8: --factory sends mission_factory.yaml's stations (CNC 1 output -> assembly line infeed).
    mission = yaml.safe_load((POC2 / "ros2_ws/src/amr_mission/config/mission_factory.yaml").read_text(encoding="utf-8"))
    result = _run(RECORD, "--dry-run", "--factory")
    assert result.returncode == 0, result.stderr
    order = next(c for c in _commands(result.stdout) if "/api/amr/orders" in c)
    for name in ("pick_up", "drop_off"):
        station = mission["stations"][name]
        assert f'"x": {station["x"]}, "y": {station["y"]}, "theta": {station["yaw"]}' in order
    assert '"x": 2.0' not in order  # not the warehouse order
    assert "order from mission_factory.yaml" in result.stdout


def test_record_without_the_flag_still_sends_the_warehouse_order():
    result = _run(RECORD, "--dry-run")
    assert "order from mission.yaml" in result.stdout
    order = next(c for c in _commands(result.stdout) if "/api/amr/orders" in c)
    assert '"x": 2.0' in order and "4.45" not in order


def test_record_refuses_an_unknown_flag():
    result = _run(RECORD, "--dry-run", "--factroy")
    assert result.returncode == 2 and "unknown argument" in result.stderr


@pytest.mark.skipif(shutil.which("make") is None, reason="make not installed")
def test_make_n_demo_passes_the_ids():
    out = subprocess.run(["make", "-n", "demo", "ROS_DOMAIN_ID=44", "GZ_PARTITION=poc2-c"], cwd=POC2,
                         capture_output=True, text=True, check=True).stdout
    assert out.strip() == "ROS_DOMAIN_ID=44 GZ_PARTITION=poc2-c bash tools/demo.sh"


# Round 3 (job 7): the older targets carry the same isolation variables, with one shared default.
ROS_TARGETS = ["build-ws", "sim", "slam", "localize", "test"]


def _make_n(*args: str) -> str:
    env = {k: v for k, v in os.environ.items() if k not in ("ROS_DOMAIN_ID", "GZ_PARTITION")}
    return subprocess.run(["make", "-n", *args], cwd=POC2, capture_output=True, text=True, check=True, env=env).stdout


def _container_runs(out: str) -> list[str]:
    return [line for line in out.splitlines() if "docker compose" in line and " run " in line]


@pytest.mark.skipif(shutil.which("make") is None, reason="make not installed")
@pytest.mark.parametrize("target", ROS_TARGETS)
def test_make_n_old_targets_carry_the_shared_default(target):
    runs = _container_runs(_make_n(target))
    assert runs, f"make -n {target} printed no container run"
    for cmd in runs:
        assert "-e ROS_DOMAIN_ID=42 -e GZ_PARTITION=poc2-demo amr" in cmd, cmd


@pytest.mark.skipif(shutil.which("make") is None, reason="make not installed")
@pytest.mark.parametrize("target", ROS_TARGETS)
def test_make_n_old_targets_pass_overrides(target):
    for cmd in _container_runs(_make_n(target, "ROS_DOMAIN_ID=43", "GZ_PARTITION=poc2-b")):
        assert "-e ROS_DOMAIN_ID=43 -e GZ_PARTITION=poc2-b amr" in cmd, cmd


@pytest.mark.skipif(shutil.which("make") is None, reason="make not installed")
def test_one_shared_default_for_old_targets_and_demo():
    """sim, slam, localize and demo must land on the same ROS domain and Gazebo partition by default."""
    demo = _make_n("demo").strip()
    assert demo == "ROS_DOMAIN_ID=42 GZ_PARTITION=poc2-demo bash tools/demo.sh"
    for target in ("sim", "slam", "localize"):
        for cmd in _container_runs(_make_n(target)):
            assert "ROS_DOMAIN_ID=42" in cmd and "GZ_PARTITION=poc2-demo" in cmd


@pytest.mark.skipif(shutil.which("make") is None, reason="make not installed")
@pytest.mark.parametrize("args, message", [
    (["ROS_DOMAIN_ID=150"], "0 to 101"),
    (["ROS_DOMAIN_ID=x"], "0 to 101"),
    (["GZ_PARTITION=a b"], "letters, digits"),
])
def test_make_ids_refuses_bad_values(args, message):
    result = subprocess.run(["make", "ids", *args], cwd=POC2, capture_output=True, text=True)
    assert result.returncode != 0
    assert message in result.stderr


def test_demo_preflight_refuses_other_amr_containers():
    """Shared defaults mean a running `make sim` would join the demo, so demo.sh must check for it."""
    text = DEMO.read_text(encoding="utf-8")
    assert "label=com.docker.compose.service=amr" in text


def test_a_second_demo_is_refused_while_the_lock_is_held(tmp_path):
    """CodeRabbit, 2026-11-29: two demos that pass preflight at the same moment would both start; demo.sh now
    takes one exclusive lock for every partition before preflight and holds it until it exits."""
    import fcntl

    lock = tmp_path / "poc2-demo.lock"
    with open(lock, "w") as held:
        fcntl.flock(held, fcntl.LOCK_EX | fcntl.LOCK_NB)
        result = _run(DEMO, POC2_DEMO_LOCK=str(lock), ROS_DOMAIN_ID="45", GZ_PARTITION="poc2-lock-test")
    assert result.returncode == 1
    assert "another demo is starting or running" in result.stderr
    assert "missing:" not in result.stderr and "blocked:" not in result.stderr  # refused before preflight ran


def test_the_lock_comes_before_preflight_and_dry_runs_skip_it():
    text = DEMO.read_text(encoding="utf-8")
    assert text.index("flock -n 9") < text.index("  preflight ||")
    dry = _run(DEMO, "--dry-run", POC2_DEMO_LOCK="/nonexistent-dir/poc2-demo.lock")
    assert dry.returncode == 0, dry.stderr


def test_record_starts_the_demo_without_terminal_input():
    """CodeRabbit, 2026-11-29: under `set -m` the demo is a background job; one that reads the terminal is
    stopped by SIGTTIN and the recording hangs, so its stdin comes from /dev/null."""
    lines = [line.strip() for line in RECORD.read_text(encoding="utf-8").splitlines()]
    assert 'bash "$HERE/tools/demo.sh" </dev/null &' in lines
