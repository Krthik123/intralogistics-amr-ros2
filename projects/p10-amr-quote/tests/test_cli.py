"""Tests for the command line: python3 -m p10 quote and world.

The refusal and bad-input tests run now. The full-run tests need the floor loader (C1), the world
writer (C1), the simulator and cost model (C2). They are skipped, with the reason printed, until
those modules are on this branch. Run from the repo root:
    python3 -m pytest projects/p10-amr-quote/tests/test_cli.py -q
"""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

PROJECT = Path(__file__).resolve().parent.parent
SRC = PROJECT / "src"
SCHEMA = PROJECT / "contracts" / "report.schema.json"
EMPTY_DECISIONS = PROJECT / "contracts" / "decisions.yaml"
DEMO_DECISIONS = PROJECT / "examples" / "decisions.demo.yaml"
FLOOR = PROJECT / "examples" / "floor_small.json"

sys.path.insert(0, str(SRC))


def _c1_c2_missing() -> list[str]:
    needed = ["p10.floor", "p10.world_sdf", "p10.fleet_sim", "p10.cost"]
    missing = [name for name in needed if importlib.util.find_spec(name) is None]
    if not FLOOR.exists():
        missing.append("examples/floor_small.json")
    return missing


MISSING = _c1_c2_missing()
needs_c1_c2 = pytest.mark.skipif(
    bool(MISSING), reason="needs P10-C1 and P10-C2 on this branch; not present: " + ", ".join(MISSING)
)


def _run(*args: str) -> subprocess.CompletedProcess:
    env = dict(os.environ, PYTHONPATH=str(SRC))
    return subprocess.run(
        [sys.executable, "-m", "p10", *args],
        cwd=PROJECT,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=300,
    )


def test_refuses_with_status_2_when_rupee_values_are_empty(tmp_path):
    result = _run("quote", "examples/floor_small.json", "--decisions", "contracts/decisions.yaml",
                  "--out", str(tmp_path / "out"))
    assert result.returncode == 2, result.stderr
    assert "refused: robot.capex_per_amr_inr is empty" in result.stdout
    assert "refused: labour.operator_wage_inr_per_hour is empty" in result.stdout
    assert not (tmp_path / "out" / "report.json").exists()


def test_refusal_happens_before_the_floor_is_read(tmp_path):
    # The floor path does not exist; the refusal must still come first, with status 2 and no crash.
    result = _run("quote", "does/not/exist.json", "--decisions", "contracts/decisions.yaml",
                  "--out", str(tmp_path / "out"))
    assert result.returncode == 2, result.stderr
    assert "refused:" in result.stdout


def test_bad_decisions_file_exits_1_with_the_key_named(tmp_path):
    bad = tmp_path / "bad.yaml"
    bad.write_text(DEMO_DECISIONS.read_text(encoding="utf-8").replace("availability: 0.92", "availability: 3"),
                   encoding="utf-8")
    result = _run("quote", "examples/floor_small.json", "--decisions", str(bad), "--out", str(tmp_path / "out"))
    assert result.returncode == 1
    assert "robot.availability" in result.stderr


def test_missing_decisions_file_exits_1(tmp_path):
    result = _run("quote", "examples/floor_small.json", "--decisions", str(tmp_path / "nope.yaml"),
                  "--out", str(tmp_path / "out"))
    assert result.returncode == 1
    assert "error:" in result.stderr


def test_unknown_command_is_an_argument_error():
    result = _run("bogus")
    assert result.returncode == 2
    assert "invalid choice" in result.stderr


@needs_c1_c2
def test_full_run_with_demo_decisions_writes_both_files(tmp_path):
    out = tmp_path / "out"
    result = _run("quote", "examples/floor_small.json", "--decisions", "examples/decisions.demo.yaml",
                  "--out", str(out))
    assert result.returncode == 0, result.stderr
    assert f"wrote {out / 'report.json'}" in result.stdout
    assert f"wrote {out / 'quote.html'}" in result.stdout
    page = (out / "quote.html").read_text(encoding="utf-8")
    assert "EXAMPLE INPUTS, NOT A QUOTE" in page
    assert "₹" in page


@needs_c1_c2
def test_full_run_report_validates_against_the_schema(tmp_path):
    out = tmp_path / "out"
    result = _run("quote", "examples/floor_small.json", "--decisions", "examples/decisions.demo.yaml",
                  "--out", str(out))
    assert result.returncode == 0, result.stderr
    data = json.loads((out / "report.json").read_text(encoding="utf-8"))
    Draft202012Validator(json.loads(SCHEMA.read_text(encoding="utf-8"))).validate(data)


@needs_c1_c2
def test_same_seed_gives_byte_identical_report(tmp_path):
    first, second = tmp_path / "a", tmp_path / "b"
    for out in (first, second):
        result = _run("quote", "examples/floor_small.json", "--decisions", "examples/decisions.demo.yaml",
                      "--out", str(out), "--seed", "1")
        assert result.returncode == 0, result.stderr
    assert (first / "report.json").read_bytes() == (second / "report.json").read_bytes()


@needs_c1_c2
def test_world_command_writes_an_sdf_file(tmp_path):
    out = tmp_path / "floor_small.sdf"
    result = _run("world", "examples/floor_small.json", "--out", str(out))
    assert result.returncode == 0, result.stderr
    assert f"wrote {out}" in result.stdout
    assert 'version="1.9"' in out.read_text(encoding="utf-8")
