"""Endpoint tests for the FastAPI dashboard (card B6), run with FastAPI's TestClient and a fake feed.

No broker is needed: FakeFeed keeps messages in memory. The real MQTT feed is started by
`uvicorn dashboard.app:app`, and that start-up is checked by hand on the PC (see PC_CHECKS.md).

Run from projects/poc-shared:
    python3 -m pytest tests/test_dashboard.py -q
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator

HERE = Path(__file__).resolve().parent
POC_SHARED = HERE.parent
CONTRACTS = POC_SHARED / "contracts"
ROS_SRC = POC_SHARED.parent / "poc2-intralogistics-amr" / "ros2_ws" / "src" / "amr_vda5050"
for folder in (POC_SHARED, CONTRACTS, ROS_SRC):
    sys.path.insert(0, str(folder))

import poc1_types  # noqa: E402
import yaml  # noqa: E402
from amr_vda5050.bridge import VdaBridge  # noqa: E402
from amr_vda5050.config import load_bridge_config  # noqa: E402
from dashboard.app import create_app  # noqa: E402

SCHEMA_DIR = HERE / "data" / "vda5050-3.0.0"
TRAILING_COMMA = re.compile(r",(\s*[}\]])")


def official_validator(name: str) -> Draft202012Validator:
    text = (SCHEMA_DIR / f"{name}.schema").read_text(encoding="utf-8")
    try:
        schema = json.loads(text)
    except json.JSONDecodeError:
        schema = json.loads(TRAILING_COMMA.sub(r"\1", text))
    return Draft202012Validator(schema)


class FakeFeed:
    """Stands in for MqttFeed: records what the app publishes and serves what the tests set."""

    def __init__(self) -> None:
        self.connected = False
        self.published: list[tuple[str, dict[str, Any], bool]] = []
        self.states: dict[str, dict[str, Any]] = {}
        self.metrics_by_source: dict[str, dict[str, Any]] = {}
        self.started = 0
        self.stopped = 0

    def start(self) -> None:
        self.started += 1

    def stop(self) -> None:
        self.stopped += 1

    def publish(self, topic: str, payload: dict[str, Any], retain: bool = False) -> None:
        self.published.append((topic, payload, retain))

    def latest(self, topic: str) -> dict[str, Any] | None:
        return self.states.get(topic)

    def metrics(self) -> dict[str, dict[str, Any]]:
        return dict(self.metrics_by_source)


@pytest.fixture
def config():
    return load_bridge_config(POC_SHARED)


@pytest.fixture
def feed():
    return FakeFeed()


@pytest.fixture
def client(feed):
    with TestClient(create_app(feed=feed)) as test_client:
        yield test_client


def test_lifespan_starts_and_stops_the_feed(feed):
    with TestClient(create_app(feed=feed)):
        assert feed.started == 1
    assert feed.stopped == 1


def test_index_page_is_served(client):
    response = client.get("/")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert "Send an OmniSort order" in response.text
    assert "Send an AMR order" in response.text


def test_config_lists_parts_destinations_and_links(client, config):
    body = client.get("/api/config").json()
    assert body["part_types"] == list(poc1_types.PART_TYPES)
    assert body["destinations"] == list(poc1_types.DESTINATIONS)
    assert body["links"] == {"foxglove": config.foxglove_url, "rerun": config.rerun_url}
    decision = yaml.safe_load((CONTRACTS / "decisions.yaml").read_text(encoding="utf-8"))
    assert body["robot_fields"] == decision["p2_6_dashboard_robot_state"]


def test_poc1_order_is_published_in_the_contract_format(client, feed):
    response = client.post("/api/orders", json={"text": "red parts to tray_a, reject damaged ones"})
    assert response.status_code == 202
    topic, payload, retain = feed.published[-1]
    assert topic == "omnisort/order"
    assert retain is False
    assert set(payload) == {"order_id", "text", "source", "sent_at"}
    assert payload["source"] == "dashboard"
    assert payload["sent_at"].endswith("Z")
    assert payload["order_id"] == response.json()["order_id"]


@pytest.mark.parametrize("text", ["ab", "x" * 301, ""])
def test_poc1_order_with_bad_text_is_refused(client, feed, text):
    response = client.post("/api/orders", json={"text": text})
    assert response.status_code == 422
    assert feed.published == []


def test_amr_order_is_published_and_matches_the_official_schema(client, feed, config):
    body = {"stations": [{"x": 2.0, "y": 1.0}, {"x": 5.0, "y": 1.0, "theta": 1.57}]}
    response = client.post("/api/amr/orders", json=body)
    assert response.status_code == 202
    topic, payload, _ = feed.published[-1]
    assert topic == config.topics["order"]
    official_validator("order").validate(payload)
    assert [node["nodeId"] for node in payload["nodes"]] == ["station-1", "station-2"]
    assert payload["orderUpdateId"] == 0


@pytest.mark.parametrize(
    "body",
    [
        {"stations": []},
        {"stations": [{"x": 1.0, "y": 1.0}] * 11},
        {"stations": [{"x": "far", "y": 1.0}]},
        {"stations": [{"x": 1000.0, "y": 1.0}]},
        {},
    ],
)
def test_amr_order_with_bad_stations_is_refused(client, feed, body):
    response = client.post("/api/amr/orders", json=body)
    assert response.status_code == 422
    assert feed.published == []


def test_status_without_a_robot_state_or_broker(client):
    body = client.get("/api/status").json()
    assert body["broker_connected"] is False
    assert body["robot"] is None
    assert body["poc1_state"] is None


def test_status_summarises_the_robot_state_from_the_bridge(client, feed, config):
    recorder: list[dict[str, Any]] = []
    bridge = VdaBridge(config, lambda topic, payload, retain: recorder.append(payload))
    bridge.on_pose(2.0, 1.0, 0.0, localized=True)
    bridge.on_battery(64.0, charging=False)
    bridge.publish_state()
    state = recorder[-1]
    official_validator("state").validate(state)
    feed.states[config.topics["state"]] = state
    feed.states[config.topics["connection"]] = {"connectionState": "ONLINE"}
    feed.connected = True

    body = client.get("/api/status").json()
    assert body["broker_connected"] is True
    assert body["robot_connection"] == "ONLINE"
    assert set(body["robot"]) == {"position", "battery_percent", "action_status", "errors"}
    assert body["robot"]["battery_percent"] == 64.0
    assert body["robot"]["position"]["localized"] is True
    assert body["robot"]["action_status"] == []


def test_status_reports_connection_state_when_the_message_exists(client, feed, config):
    feed.states[config.topics["connection"]] = {"connectionState": "OFFLINE"}
    body = client.get("/api/status").json()
    assert body["robot_connection"] == "OFFLINE"


def test_status_passes_poc1_state_through(client, feed):
    feed.states["omnisort/state"] = {"order_id": "o-1", "status": "executing", "sub_task": None, "retries": 0}
    body = client.get("/api/status").json()
    assert body["poc1_state"]["status"] == "executing"


def test_metrics_are_returned_per_source(client, feed):
    feed.metrics_by_source = {
        "poc1": {"source": "poc1", "trials": 50, "plan_success_rate": 0.9},
        "poc2": {"source": "poc2", "trials": 10, "control_hz": 20.0},
    }
    body = client.get("/api/metrics").json()
    assert set(body["sources"]) == {"poc1", "poc2"}
    assert body["sources"]["poc1"]["trials"] == 50
