"""Load the shared settings the bridge and the dashboard need.

Topic names come from contracts/mqtt_topics.json. Identity (manufacturer, serial number),
timings and the dashboard links come from contracts/decisions.yaml, section b6_bridge_and_dashboard.
Nothing is typed in here except the names of those two files.
The environment variables MQTT_HOST and MQTT_PORT, when set and not empty, override the broker host and
port from mqtt_topics.json. docker-compose.yml sets MQTT_HOST=broker for the amr container, where the
file's 127.0.0.1 would mean the container itself. On the PC nothing is set, so the file value is used.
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
ENV_BROKER_HOST = "MQTT_HOST"
ENV_BROKER_PORT = "MQTT_PORT"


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


def broker_address(broker: dict[str, Any], env: dict[str, str] | None = None) -> tuple[str, int]:
    """Broker host and port: MQTT_HOST / MQTT_PORT from the environment win; otherwise the file's values.

    An empty variable counts as not set. A port that is not a whole number from 1 to 65535 stops start-up.
    """
    environ = os.environ if env is None else env
    host = environ.get(ENV_BROKER_HOST, "").strip() or str(broker["host"]).strip()
    if not host:
        raise ValueError(f"broker host is empty (set {ENV_BROKER_HOST} or broker.host in {TOPICS_FILE})")
    port_text = environ.get(ENV_BROKER_PORT, "").strip()
    where = ENV_BROKER_PORT if port_text else f"broker.port in {TOPICS_FILE}"
    raw_port: Any = port_text if port_text else broker["port"]
    try:
        port = int(raw_port)
    except (TypeError, ValueError):
        raise ValueError(f"{where} must be a whole number, got {raw_port!r}") from None
    if isinstance(raw_port, (bool, float)) or not 1 <= port <= 65535:
        raise ValueError(f"{where} must be a whole number from 1 to 65535, got {raw_port!r}")
    return host, port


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

    broker_host, broker_port = broker_address(topics_doc["broker"])
    return BridgeConfig(
        manufacturer=manufacturer,
        serial_number=serial_number,
        state_interval_s=interval,
        broker_host=broker_host,
        broker_port=broker_port,
        dashboard_port=int(section["dashboard_port"]),
        foxglove_url=str(section["foxglove_url"]),
        rerun_url=str(section["rerun_url"]),
        topics=topics,
    )
