#!/usr/bin/env python3
"""Static checks for the shared stack files (docker-compose.yml and mosquitto.conf), no Docker needed.

Checks:
  - the compose file defines the broker, amr and dashboard services;
  - every published port is bound to 127.0.0.1, so the broker and dashboard are not open on the network;
  - the Mosquitto config declares an explicit listener on 1883.

Run from anywhere:
    python3 projects/poc-shared/tools/check_stack_files.py
Exit status 0 when all checks pass, 1 when a problem is printed.
"""

from __future__ import annotations

import sys
from pathlib import Path

import yaml

POC_SHARED = Path(__file__).resolve().parents[1]
COMPOSE = POC_SHARED / "docker-compose.yml"
MOSQUITTO = POC_SHARED / "mosquitto" / "mosquitto.conf"
REQUIRED_SERVICES = {"broker", "amr", "dashboard"}


def check_compose(path: Path) -> list[str]:
    """Return problems in the compose file; an empty list means it is as described in the card."""
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    problems = []
    services = set((data or {}).get("services", {}))
    missing = REQUIRED_SERVICES - services
    if missing:
        problems.append(f"docker-compose.yml: missing service(s) {sorted(missing)}")
    for name, spec in (data or {}).get("services", {}).items():
        for port in spec.get("ports", []):
            if not str(port).startswith("127.0.0.1:"):
                problems.append(f"docker-compose.yml: service {name} publishes {port!r} on all interfaces")
    return problems


def check_mosquitto(path: Path) -> list[str]:
    """Return problems in the Mosquitto config."""
    lines = [line.strip() for line in path.read_text(encoding="utf-8").splitlines()]
    if "listener 1883" not in lines:
        return ["mosquitto.conf: no explicit `listener 1883` line"]
    return []


def main() -> int:
    problems = check_compose(COMPOSE) + check_mosquitto(MOSQUITTO)
    if problems:
        print("\n".join(f"FAIL {p}" for p in problems))
        return 1
    print("stack files OK: services present, ports on 127.0.0.1, broker listener declared")
    return 0


if __name__ == "__main__":
    sys.exit(main())
