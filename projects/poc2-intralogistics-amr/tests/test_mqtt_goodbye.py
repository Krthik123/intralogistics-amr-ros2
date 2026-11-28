"""Tests for the bridge's MQTT goodbye in amr_vda5050/mqtt_link.py (CodeRabbit review, 2026-11-29).

Why: the broker sends the last will only when the robot drops off; on a clean stop it sends nothing, so the
retained ONLINE stayed on the broker and the next demo's dashboard read it as a live robot. Now `stop`
publishes a retained OFFLINE, waits for it (bounded), then disconnects and stops the network thread.
paho-mqtt is not installed on the PC, so a fake `paho.mqtt.client` records the calls. No broker, no ROS.
Run from the repo root:
    python3 -m pytest projects/poc2-intralogistics-amr/tests/test_mqtt_goodbye.py -q
"""

from __future__ import annotations

import json
import sys
import types
from pathlib import Path

import pytest

POC2 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(POC2 / "ros2_ws" / "src" / "amr_vda5050"))


class FakeInfo:
    def __init__(self, published: bool, error: Exception | None) -> None:
        self._published = published
        self._error = error
        self.waited_with = None

    def wait_for_publish(self, timeout=None):
        self.waited_with = timeout
        if self._error is not None:
            raise self._error

    def is_published(self) -> bool:
        return self._published


class FakeClient:
    def __init__(self, *args, **kwargs) -> None:
        self.calls: list[tuple] = []
        self.next_info = FakeInfo(True, None)

    def will_set(self, topic, payload, qos, retain):
        self.calls.append(("will_set", topic, json.loads(payload), retain))

    def publish(self, topic, payload, qos, retain):
        self.calls.append(("publish", topic, json.loads(payload), retain))
        return self.next_info

    def disconnect(self):
        self.calls.append(("disconnect",))

    def loop_stop(self):
        self.calls.append(("loop_stop",))


@pytest.fixture
def link(monkeypatch):
    client_module = types.ModuleType("paho.mqtt.client")
    client_module.Client = FakeClient
    client_module.CallbackAPIVersion = types.SimpleNamespace(VERSION2=2)
    client_module.MQTTMessage = object
    mqtt_pkg = types.ModuleType("paho.mqtt")
    mqtt_pkg.client = client_module
    paho_pkg = types.ModuleType("paho")
    paho_pkg.mqtt = mqtt_pkg
    monkeypatch.setitem(sys.modules, "paho", paho_pkg)
    monkeypatch.setitem(sys.modules, "paho.mqtt", mqtt_pkg)
    monkeypatch.setitem(sys.modules, "paho.mqtt.client", client_module)
    monkeypatch.delitem(sys.modules, "amr_vda5050.mqtt_link", raising=False)

    from amr_vda5050.bridge import VdaBridge
    from amr_vda5050.config import load_bridge_config
    from amr_vda5050.mqtt_link import GOODBYE_TIMEOUT_S, MqttLink

    config = load_bridge_config()
    bridge = VdaBridge(config, lambda *a: None)
    made = MqttLink(config, lambda *a: None, lambda: None, will_payload=bridge.connection_will())
    return made, bridge, config, GOODBYE_TIMEOUT_S


def test_the_registered_last_will_is_connection_broken(link):
    made, _, config, _ = link
    name, topic, payload, retain = made._client.calls[0]
    assert (name, topic, retain) == ("will_set", config.topics["connection"], True)
    assert payload["connectionState"] == "CONNECTION_BROKEN"


def test_stop_publishes_a_retained_offline_then_disconnects_then_stops_the_loop(link):
    made, bridge, config, timeout = link
    made._client.calls.clear()
    made.stop(goodbye=bridge.connection_goodbye())
    names = [c[0] for c in made._client.calls]
    assert names == ["publish", "disconnect", "loop_stop"]
    _, topic, payload, retain = made._client.calls[0]
    assert topic == config.topics["connection"] and retain is True
    assert payload["connectionState"] == "OFFLINE"
    assert made._client.next_info.waited_with == timeout


@pytest.mark.parametrize("info", [FakeInfo(False, None), FakeInfo(False, RuntimeError("not connected"))])
def test_an_unconfirmed_goodbye_is_logged_and_still_disconnects(link, info, caplog):
    made, bridge, _, _ = link
    made._client.next_info = info
    made._client.calls.clear()
    with caplog.at_level("WARNING", logger="amr_vda5050.mqtt"):
        made.stop(goodbye=bridge.connection_goodbye())
    assert [c[0] for c in made._client.calls] == ["publish", "disconnect", "loop_stop"]
    assert "goodbye" in caplog.text


def test_stop_without_a_goodbye_only_disconnects(link):
    made, _, _, _ = link
    made._client.calls.clear()
    made.stop()
    assert [c[0] for c in made._client.calls] == ["disconnect", "loop_stop"]
