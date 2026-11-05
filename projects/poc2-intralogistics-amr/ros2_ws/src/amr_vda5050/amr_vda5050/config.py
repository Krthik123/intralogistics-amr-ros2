"""Load the shared settings the bridge and the dashboard need.

Topic names come from contracts/mqtt_topics.json. Identity (manufacturer, serial number),
timings and the dashboard links come from contracts/decisions.yaml, section b6_bridge_and_dashboard.
Nothing is typed in here except the names of those two files.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

ENV_SHARED_DIR = "POC_SHARED_DIR"  # set this when the package is installed away from the repo
TOPICS_FILE = "mqtt_topics.json"
DECISIONS_FILE = "decisions.yaml"
BRIDGE_SECTION = "b6_bridge_and_dashboard"
VDA_KINDS = ("order", "instantActions", "state", "connection")
FORBIDDEN_TOPIC_CHARS = ("/", "+", "#")


@dataclass(frozen=True)
class BridgeConfig:
    """Every value the bridge and the dashboard read at start-up."""

    manufacturer: str
    serial_number: str
    state_interval_s: float
    broker_host: str
    broker_port: int
    dashboard_port: int
    foxglove_url: str
    rerun_url: str
    topics: dict[str, str] = field(default_factory=dict)  # VDA kind -> full topic name


def find_poc_shared(start: Path | None = None) -> Path:
    """Return the projects/poc-shared folder: from the environment, or by walking up from this file."""
    env_value = os.environ.get(ENV_SHARED_DIR)
    if env_value:
        root = Path(env_value)
        if (root / "contracts" / DECISIONS_FILE).is_file():
            return root
        raise FileNotFoundError(f"{ENV_SHARED_DIR}={env_value} has no contracts/{DECISIONS_FILE}")
    here = (start or Path(__file__)).resolve()
    for parent in here.parents:
        candidate = parent / "projects" / "poc-shared"
        if (candidate / "contracts" / DECISIONS_FILE).is_file():
            return candidate
    raise FileNotFoundError("projects/poc-shared/contracts not found; set POC_SHARED_DIR")


def load_mqtt_topics(poc_shared: Path) -> dict[str, Any]:
    """The whole mqtt_topics.json document (broker settings and every topic)."""
    return json.loads((poc_shared / "contracts" / TOPICS_FILE).read_text(encoding="utf-8"))


def load_decisions(poc_shared: Path) -> dict[str, Any]:
    """The whole decisions.yaml document, one key per decision."""
    text = (poc_shared / "contracts" / DECISIONS_FILE).read_text(encoding="utf-8")
    data = yaml.safe_load(text)
    if not isinstance(data, dict):
        raise ValueError(f"{DECISIONS_FILE} must be a mapping at the top level")
    return data


def _check_topic_word(name: str, value: Any) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty text value")
    for char in FORBIDDEN_TOPIC_CHARS:
        if char in value:
            raise ValueError(f"{name} must be one MQTT topic word, found {char!r} in {value!r}")
    return value


def resolve_topic(template: str, manufacturer: str, serial_number: str) -> str:
    """Fill <manufacturer> and <serial> in a topic template from mqtt_topics.json."""
    return template.replace("<manufacturer>", manufacturer).replace("<serial>", serial_number)


def load_bridge_config(poc_shared: Path | None = None) -> BridgeConfig:
    """Build the BridgeConfig from the two contract files. Raises ValueError on a bad value."""
    shared = poc_shared or find_poc_shared()
    topics_doc = load_mqtt_topics(shared)
    section = load_decisions(shared).get(BRIDGE_SECTION)
    if not isinstance(section, dict):
        raise ValueError(f"{DECISIONS_FILE} has no section {BRIDGE_SECTION!r}")

    manufacturer = _check_topic_word("manufacturer", section["manufacturer"])
    serial_number = _check_topic_word("serial_number", section["serial_number"])
    interval = float(section["state_interval_s"])
    if interval <= 0:
        raise ValueError("state_interval_s must be above 0")

    topics: dict[str, str] = {}
    for kind in VDA_KINDS:
        template = f"uagv/v3/<manufacturer>/<serial>/{kind}"
        if template not in topics_doc["topics"]:
            raise ValueError(f"{TOPICS_FILE} has no topic {template!r}")
        topics[kind] = resolve_topic(template, manufacturer, serial_number)

    broker = topics_doc["broker"]
    return BridgeConfig(
        manufacturer=manufacturer,
        serial_number=serial_number,
        state_interval_s=interval,
        broker_host=str(broker["host"]),
        broker_port=int(broker["port"]),
        dashboard_port=int(section["dashboard_port"]),
        foxglove_url=str(section["foxglove_url"]),
        rerun_url=str(section["rerun_url"]),
        topics=topics,
    )
