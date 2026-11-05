"""Round trip through a real MQTT broker (card B6): bridge, dashboard feed and HTTP endpoints together.

Needs a broker on 127.0.0.1:1883 (on the PC: Mosquitto 2 with mosquitto/mosquitto.conf). When no broker
listens, every test is skipped with a clear reason, so the suite still passes on a machine without Docker.

Run from projects/poc-shared while the broker is up:
    python3 -m pytest tests/test_broker_roundtrip.py -q
"""

from __future__ import annotations

import json
import socket
import sys
import time
from pathlib import Path

import paho.mqtt.client as mqtt
import pytest
from fastapi.testclient import TestClient

HERE = Path(__file__).resolve().parent
POC_SHARED = HERE.parent
ROS_SRC = POC_SHARED.parent / "poc2-intralogistics-amr" / "ros2_ws" / "src" / "amr_vda5050"
for folder in (POC_SHARED, ROS_SRC):
    sys.path.insert(0, str(folder))

from amr_vda5050.bridge import VdaBridge  # noqa: E402
from amr_vda5050.config import load_bridge_config  # noqa: E402
from amr_vda5050.mqtt_link import MqttLink  # noqa: E402
from dashboard.app import create_app  # noqa: E402
from dashboard.mqtt_feed import MqttFeed  # noqa: E402

CONFIG = load_bridge_config(POC_SHARED)


def broker_is_up() -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.settimeout(0.5)
        return probe.connect_ex((CONFIG.broker_host, CONFIG.broker_port)) == 0


pytestmark = pytest.mark.skipif(not broker_is_up(), reason="no MQTT broker on 127.0.0.1:1883")


def wait_for(condition, timeout_s: float = 10.0) -> bool:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if condition():
            return True
        time.sleep(0.1)
    return False


@pytest.fixture
def robot_side():
    """The bridge with its real MQTT link, as the robot runs it."""
    holder: dict[str, MqttLink] = {}
    bridge = VdaBridge(CONFIG, lambda topic, payload, retain: holder["link"].publish(topic, payload, retain))
    link = MqttLink(CONFIG, on_message=bridge.handle_message, on_connected=bridge.announce_online,
                    will_payload=bridge.connection_will())
    holder["link"] = link
    link.start()
    yield bridge
    link.stop()


@pytest.fixture
def dashboard_side():
    """The dashboard app with its real MQTT feed, started by the TestClient lifespan."""
    feed = MqttFeed(CONFIG, "omnisort/state", "dashboard/metrics")
    with TestClient(create_app(feed=feed, config=CONFIG)) as client:
        assert wait_for(lambda: feed.connected), "dashboard did not connect to the broker"
        yield client, feed


def test_robot_comes_online_and_dashboard_sees_it(robot_side, dashboard_side):
    client, _ = dashboard_side
    assert wait_for(lambda: client.get("/api/status").json()["robot_connection"] == "ONLINE")


def test_amr_order_from_dashboard_reaches_the_bridge(robot_side, dashboard_side):
    client, _ = dashboard_side
    response = client.post("/api/amr/orders", json={"stations": [{"x": 2.0, "y": 1.0}, {"x": 5.0, "y": 1.0}]})
    assert response.status_code == 202
    order_id = response.json()["orderId"]
    assert wait_for(lambda: robot_side.snapshot()["orderId"] == order_id)
    goal = robot_side.take_next_goal()
    assert goal is not None and goal.node_id == "station-1"


def test_robot_state_reaches_the_dashboard(robot_side, dashboard_side):
    client, _ = dashboard_side
    robot_side.on_pose(2.0, 1.0, 0.5, localized=True)
    robot_side.on_battery(81.0, charging=False)
    robot_side.publish_state()
    assert wait_for(lambda: (client.get("/api/status").json()["robot"] or {}).get("battery_percent") == 81.0)
    position = client.get("/api/status").json()["robot"]["position"]
    assert position == {"x": 2.0, "y": 1.0, "theta": 0.5, "localized": True}


def test_cancel_instant_action_from_the_fleet_side_is_obeyed(robot_side, dashboard_side):
    fleet = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    fleet.connect(CONFIG.broker_host, CONFIG.broker_port)
    fleet.loop_start()
    try:
        message = {
            "headerId": 1,
            "timestamp": "2026-11-05T06:00:00.000Z",
            "version": "3.0.0",
            "manufacturer": CONFIG.manufacturer,
            "serialNumber": CONFIG.serial_number,
            "actions": [{"actionType": "cancelOrder", "actionId": "roundtrip-cancel", "blockingType": "NONE"}],
        }
        fleet.publish(CONFIG.topics["instantActions"], json.dumps(message), qos=1)
        assert wait_for(lambda: robot_side.take_cancel_request())
    finally:
        fleet.loop_stop()
        fleet.disconnect()
