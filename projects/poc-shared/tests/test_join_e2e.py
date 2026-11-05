"""End-to-end test of block J1: a fake AMR docks, sends its order, and the arm station replies done.

The broker is replaced by FakeBus: it delivers each publish to its subscribers at once and keeps
the last retained message per topic, which is what Mosquitto does for retain=true. The arm is a
FakeArm, except for the last test, which uses the real MuJoCo placement when MuJoCo is installed.

Run from the repository root:
    python3 -m pytest projects/poc-shared/tests/test_join_e2e.py -q
Needs pytest, PyYAML and, for the last test only, mujoco==3.17.0.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Callable

import pytest

REPO = Path(__file__).resolve().parents[3]
POC_SHARED = REPO / "projects" / "poc-shared"
STATION_DIR = REPO / "projects" / "poc1-omnisort-vla" / "omnisort"
sys.path.insert(0, str(POC_SHARED / "join"))
sys.path.insert(0, str(POC_SHARED / "contracts"))
sys.path.insert(0, str(STATION_DIR))

import join_messages as jm  # noqa: E402
import station  # noqa: E402


class FakeBus:
    """In-process stand-in for the Mosquitto broker: synchronous delivery and retained messages."""

    def __init__(self) -> None:
        self.subscribers: dict[str, list[Callable[[dict[str, Any]], Any]]] = {}
        self.retained: dict[str, dict[str, Any]] = {}
        self.log: list[tuple[str, dict[str, Any], bool]] = []

    def subscribe(self, topic: str, handler: Callable[[dict[str, Any]], Any]) -> None:
        self.subscribers.setdefault(topic, []).append(handler)

    def publish(self, topic: str, payload: dict[str, Any], retain: bool = False) -> None:
        # Round-trip through JSON, as the real broker does, so non-JSON values fail here.
        wire = json.loads(json.dumps(payload))
        self.log.append((topic, wire, retain))
        if retain:
            self.retained[topic] = wire
        for handler in self.subscribers.get(topic, []):
            handler(wire)

    def states(self) -> list[dict[str, Any]]:
        return [payload for topic, payload, _ in self.log if topic == jm.STATE_TOPIC]


class FakeAmr:
    """A docked AMR: waits for the hand-off rule, then sends one order to omnisort/order."""

    def __init__(self, bus: FakeBus, hand_off: str) -> None:
        self.bus = bus
        self.hand_off = hand_off
        self.may_leave = False

    def dock_and_send(self, order_id: str, text: str) -> bool:
        ready_state = self.bus.retained.get(jm.STATE_TOPIC)
        if not jm.may_send_order(ready_state, self.hand_off):
            return False  # arm not ready yet; the AMR waits and sends nothing
        order = jm.build_amr_order(order_id, text, sent_at="2026-11-05T06:00:00Z")
        self.bus.publish(jm.ORDER_TOPIC, order, False)
        return True

    def leave_if_done(self) -> bool:
        state = self.bus.retained.get(jm.STATE_TOPIC) or {}
        self.may_leave = state.get("status") in ("done", "failed")
        return self.may_leave


class FakeArm:
    """Returns a fixed result for every load_tote call and remembers which orders it got."""

    def __init__(self, result: bool = True, crash: bool = False) -> None:
        self.result = result
        self.crash = crash
        self.loaded: list[str] = []

    def load_tote(self, order_id: str) -> bool:
        self.loaded.append(order_id)
        if self.crash:
            raise RuntimeError("simulated crash")
        return self.result


def _run_station(arm: Any, hand_off: str = "amr_docks_then_sends_order"):
    bus = FakeBus()
    handler = station.ArmStation(arm, lambda topic, payload, retain: bus.publish(topic, payload, retain))
    bus.subscribe(jm.ORDER_TOPIC, handler.on_order)
    handler.announce_ready()
    amr = FakeAmr(bus, hand_off)
    return bus, handler, amr


def test_amr_order_gets_done_and_amr_may_leave():
    arm = FakeArm(result=True)
    bus, _, amr = _run_station(arm)
    assert amr.dock_and_send("order-1", "red parts to tray A, reject damaged ones")
    assert arm.loaded == ["order-1"]
    statuses = [s["status"] for s in bus.states()]
    assert statuses == ["idle", "executing", "done"]
    final = bus.retained[jm.STATE_TOPIC]
    assert final["order_id"] == "order-1"
    assert final["retries"] == 0 and final["sub_task"] is None
    assert amr.leave_if_done() is True


def test_failed_load_is_reported_as_failed():
    arm = FakeArm(result=False)
    bus, _, amr = _run_station(arm)
    amr.dock_and_send("order-2", "blue parts to tray B")
    assert [s["status"] for s in bus.states()] == ["idle", "executing", "failed"]
    assert amr.leave_if_done() is True


def test_crash_in_arm_still_reaches_the_amr_as_failed():
    bus, _, amr = _run_station(FakeArm(crash=True))
    amr.dock_and_send("order-3", "blue parts to tray B")
    assert bus.states()[-1]["status"] == "failed"


def test_dashboard_order_is_ignored_by_the_station():
    arm = FakeArm(result=True)
    bus, handler, _ = _run_station(arm)
    dashboard_order = {
        "order_id": "dash-1",
        "text": "red parts to tray A",
        "source": "dashboard",
        "sent_at": "2026-11-05T06:00:00Z",
    }
    bus.publish(jm.ORDER_TOPIC, dashboard_order, False)
    assert arm.loaded == []
    assert handler.on_order(dashboard_order) is None


def test_bad_order_is_ignored_and_not_loaded():
    arm = FakeArm(result=True)
    bus, handler, _ = _run_station(arm)
    assert handler.on_order({"order_id": "x", "text": "", "source": "amr", "sent_at": "2026-11-05T06:00:00Z"}) is None
    assert arm.loaded == []
    assert [s["status"] for s in bus.states()] == ["idle"]


def test_arm_ready_hand_off_waits_for_idle_before_sending():
    arm = FakeArm(result=True)
    bus = FakeBus()
    handler = station.ArmStation(arm, lambda t, p, r: bus.publish(t, p, r))
    bus.subscribe(jm.ORDER_TOPIC, handler.on_order)
    amr = FakeAmr(bus, "arm_ready_then_amr_sends")
    assert amr.dock_and_send("order-4", "red parts to tray A") is False  # nothing announced yet
    handler.announce_ready()
    assert amr.dock_and_send("order-4", "red parts to tray A") is True
    assert bus.states()[-1]["status"] == "done"


def test_order_payload_fields_match_the_contract():
    topics = json.loads((POC_SHARED / "contracts" / "mqtt_topics.json").read_text(encoding="utf-8"))
    order_fields = set(topics["topics"][jm.ORDER_TOPIC]["payload"])
    state_fields = set(topics["topics"][jm.STATE_TOPIC]["payload"])
    order = jm.build_amr_order("order-5", "red parts to tray A", sent_at="2026-11-05T06:00:00Z")
    state = jm.build_station_state("order-5", "done")
    assert set(order) == order_fields
    assert set(state) == state_fields
    assert order["source"] == "amr"
    assert topics["topics"][jm.ORDER_TOPIC]["retain"] is False
    assert topics["topics"][jm.STATE_TOPIC]["retain"] is True
    listed = topics["topics"][jm.STATE_TOPIC]["payload"]["status"].split("one of: ")[1]
    assert tuple(listed.split(", ")) == jm.STATE_STATUSES


def test_validation_rejects_bad_values():
    with pytest.raises(ValueError):
        jm.build_amr_order("o", "t", sent_at="2026-11-05 06:00:00")  # no Z
    with pytest.raises(ValueError):
        jm.build_station_state("o", "waiting")
    with pytest.raises(ValueError):
        jm.validate_order({"order_id": "o", "text": "t", "source": "robot", "sent_at": "2026-11-05T06:00:00Z"})


def test_hand_off_rule_is_read_from_decisions():
    assert jm.hand_off_order() in jm.HAND_OFF_CHOICES


def test_mujoco_station_places_tote_on_slot():
    pytest.importorskip("mujoco")
    arm = station.MuJoCoStationArm()
    assert arm.load_tote("order-6") is True
    assert arm.load_tote("order-7") is True  # a second order starts from a fresh tote
    bus, _, amr = _run_station(arm)
    amr.dock_and_send("order-8", "red parts to tray A")
    assert bus.states()[-1]["status"] == "done"


def test_rest_check_fails_when_tote_misses_the_slot():
    assert station.tote_at_rest([0.0, 0.0, station.TABLE_TOP_Z_M + station.TOTE_HALF_SIZE_M[2]]) is True
    assert station.tote_at_rest([0.2, 0.0, station.TABLE_TOP_Z_M + station.TOTE_HALF_SIZE_M[2]]) is False
    assert station.tote_at_rest([0.0, 0.0, 0.1]) is False  # tote fell to the floor


def test_real_paho_clients_over_in_process_broker():
    """The same hand-off over real MQTT: paho clients, an in-process amqtt broker, a free port."""
    pytest.importorskip("amqtt")
    import asyncio
    import socket
    import threading
    import time

    import paho.mqtt.client as mqtt
    from amqtt.broker import Broker

    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    config = {
        "listeners": {"default": {"type": "tcp", "bind": f"127.0.0.1:{port}"}},
        "auth": {"allow-anonymous": True, "plugins": ["auth_anonymous"]},
    }
    loop = asyncio.new_event_loop()

    def run_broker() -> None:
        asyncio.set_event_loop(loop)
        broker = Broker(config, loop=loop)
        loop.run_until_complete(broker.start())
        loop.run_forever()

    threading.Thread(target=run_broker, daemon=True).start()
    time.sleep(1.5)  # give the broker time to bind

    class OneToteArm:
        def load_tote(self, order_id: str) -> bool:
            return True

    station_client, _ = station.make_mqtt_station("127.0.0.1", port, OneToteArm())
    amr_seen: list[dict[str, Any]] = []
    amr = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)

    def amr_on_connect(client, userdata, flags, reason_code, properties):
        client.subscribe(jm.STATE_TOPIC, qos=1)

    amr.on_connect = amr_on_connect
    amr.on_message = lambda client, userdata, message: amr_seen.append(json.loads(message.payload))
    station_client.loop_start()
    amr.connect("127.0.0.1", port)
    amr.loop_start()
    try:
        deadline = time.time() + 5
        while time.time() < deadline and not any(s["status"] == "idle" for s in amr_seen):
            time.sleep(0.05)
        amr.publish(jm.ORDER_TOPIC, json.dumps(jm.build_amr_order("paho-1", "red parts to tray A")), qos=1)
        deadline = time.time() + 5
        while time.time() < deadline and not any(s["status"] == "done" for s in amr_seen):
            time.sleep(0.05)
    finally:
        amr.loop_stop()
        amr.disconnect()
        station_client.loop_stop()
        station_client.disconnect()
        loop.call_soon_threadsafe(loop.stop)

    statuses = [s["status"] for s in amr_seen]
    assert statuses[:1] == ["idle"]
    assert statuses[-2:] == ["executing", "done"]
    assert amr_seen[-1]["order_id"] == "paho-1"
