"""README-ship-draft.md: every container command for a ROS test carries the demo's ROS domain (CodeRabbit, 2026-11-29).

Why: the Makefile runs `make sim` and `make localize` on ROS_DOMAIN_ID 42 / GZ_PARTITION poc2-demo. A test started
with a plain `docker compose run` is on domain 0, sees no robot, and the P2-3 gate times out. Plain Python.
Run from the repo root:
    python3 -m pytest projects/poc2-intralogistics-amr/tests/test_ship_draft_commands.py -q
"""

from __future__ import annotations

import re
from pathlib import Path

POC2 = Path(__file__).resolve().parents[1]


def _makefile_default(name: str) -> str:
    match = re.search(rf"^{name} \?= (\S+)$", (POC2 / "Makefile").read_text(encoding="utf-8"), re.M)
    assert match, f"{name} default not found in the Makefile"
    return match.group(1)


def test_every_compose_run_in_the_ship_draft_uses_the_makefile_domain_and_partition():
    draft = (POC2 / "README-ship-draft.md").read_text(encoding="utf-8")
    runs = re.findall(r"docker compose [^`]*? run [^`]*", draft)
    assert runs, "expected at least one docker compose run command in README-ship-draft.md"
    domain, partition = _makefile_default("ROS_DOMAIN_ID"), _makefile_default("GZ_PARTITION")
    for command in runs:
        assert f"-e ROS_DOMAIN_ID={domain}" in command, command
        assert f"-e GZ_PARTITION={partition}" in command, command
