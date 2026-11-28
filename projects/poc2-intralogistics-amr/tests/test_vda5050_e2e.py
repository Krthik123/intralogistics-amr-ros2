"""End-to-end test of step 6 without installs: dashboard order -> MQTT -> VDA 5050 bridge -> Nav2 goal.

Backlog job Q13 (2026-11-29). The real pieces run: the dashboard's AMR order endpoint and its MQTT feed
(projects/poc-shared/dashboard), the bridge core and its MQTT link (amr_vda5050), and the ROS node's loop
(amr_vda5050/ros_node.py). Only the outside world is fake, in memory:
  - paho-mqtt: a fake client per program, all wired to one FakeBroker that keeps retained messages, delivers
    each publish to the matching subscribers and sends a client's last will when it drops off;
  - FastAPI and pydantic: just enough to import dashboard/app.py and call its endpoint functions (the HTTP
    checks of the request body are tested in poc-shared/tests/test_dashboard.py, inside the image);
  - rclpy, geometry_msgs, sensor_msgs and nav2_simple_commander: a FakeNavigator that records goToPose and
    lets the test say when a goal is done.
Every VDA 5050 message that crosses the fake broker is checked against the official 3.0.0 schemas saved in
projects/poc-shared/tests/data/vda5050-3.0.0. No broker, no ROS, no simulator.
Run from the repo root:
    python3 -m pytest projects/poc2-intralogistics-amr/tests/test_vda5050_e2e.py -q
"""

from __future__ import annotations

import json
import math
import re
import sys
import types
from enum import Enum
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator

POC2 = Path(__file__).resolve().parents[1]
POC_SHARED = POC2.parent / "poc-shared"
BRIDGE_SRC = POC2 / "ros2_ws" / "src" / "amr_vda5050"
SCHEMA_DIR = POC_SHARED / "tests" / "data" / "vda5050-3.0.0"
TRAILING_COMMA = re.compile(r",(\s*[}\]])")  # the official order.schema has one trailing comma
VDA_KINDS = ("order", "instantActions", "state", "connection")


# ----- the official schemas --------------------------------------------------------------


def official_validator(kind: str) -> Draft202012Validator:
    text = (SCHEMA_DIR / f"{kind}.schema").read_text(encoding="utf-8")
    try:
        schema = json.loads(text)
    except json.JSONDecodeError:
        schema = json.loads(TRAILING_COMMA.sub(r"\1", text))
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


VALIDATORS = {kind: official_validator(kind) for kind in VDA_KINDS}


def schema_errors(kind: str, message: dict[str, Any]) -> list[str]:
    return [f"{'/'.join(map(str, e.path))}: {e.message}" for e in VALIDATORS[kind].iter_errors(message)]


# ----- fake MQTT: one broker, a paho-like client per program ----------------------------------


class FakeBroker:
    """Retained messages, exact-topic subscriptions and last wills, like Mosquitto for these topics."""

    def __init__(self) -> None:
        self.clients: list[FakeClient] = []
        self.retained: dict[str, bytes] = {}
        self.wire: list[tuple[str, str, dict[str, Any], bool]] = []  # client id, topic, payload, retain

    def publish(self, sender: str, topic: str, payload: bytes, retain: bool) -> None:
        self.wire.append((sender, topic, json.loads(payload), retain))
        if retain:
            self.retained[topic] = payload
        for client in list(self.clients):
            if topic in client.subscriptions:
                client.deliver(topic, payload)

    def drop(self, client: FakeClient) -> None:
        """The client vanished without DISCONNECT: the broker publishes its last will."""
        self.clients.remove(client)
        if client.will is not None:
            self.publish(client.client_id, *client.will)


BROKER = FakeBroker()


class FakeReason:
    is_failure = False


class FakeInfo:
    def wait_for_publish(self, timeout: float | None = None) -> None:
        return None

    def is_published(self) -> bool:
        return True


class FakeMessage:
    def __init__(self, topic: str, payload: bytes) -> None:
        self.topic = topic
        self.payload = payload


class FakeClient:
    def __init__(self, api_version: Any, client_id: str = "") -> None:
        self.client_id = client_id
        self.subscriptions: set[str] = set()
        self.will: tuple[str, bytes, bool] | None = None
        self.address: tuple[str, int] | None = None
        self.on_connect = self.on_disconnect = self.on_message = None

    def will_set(self, topic: str, payload: str, qos: int = 0, retain: bool = False) -> None:
        self.will = (topic, payload.encode("utf-8"), retain)

    def connect_async(self, host: str, port: int, keepalive: int = 60) -> None:
        self.address = (host, port)

    def loop_start(self) -> None:
        """Connects at once (the real client connects in its thread) and calls on_connect."""
        BROKER.clients.append(self)
        if self.on_connect is not None:
            self.on_connect(self, None, {}, FakeReason(), None)

    def loop_stop(self) -> None:
        return None

    def disconnect(self) -> None:
        """A clean DISCONNECT: the broker forgets the client and does not send its will."""
        if self in BROKER.clients:
            BROKER.clients.remove(self)

    def subscribe(self, topic: str, qos: int = 0) -> None:
        self.subscriptions.add(topic)
        if topic in BROKER.retained:
            self.deliver(topic, BROKER.retained[topic])

    def publish(self, topic: str, payload: str, qos: int = 0, retain: bool = False) -> FakeInfo:
        BROKER.publish(self.client_id, topic, payload.encode("utf-8"), retain)
        return FakeInfo()

    def deliver(self, topic: str, payload: bytes) -> None:
        if self.on_message is not None:
            self.on_message(self, None, FakeMessage(topic, payload))


# ----- fake FastAPI and pydantic (import only; routes are called as plain functions) ----------


class FakeFastAPI:
    def __init__(self, **kwargs: Any) -> None:
        self.routes: dict[tuple[str, str], Any] = {}

    def _route(self, method: str, path: str):
        def register(function):
            self.routes[(method, path)] = function
            return function

        return register

    def get(self, path: str, **kwargs: Any):
        return self._route("GET", path)

    def post(self, path: str, **kwargs: Any):
        return self._route("POST", path)


class FakeHTTPException(Exception):
    def __init__(self, status_code: int, detail: Any = None) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


class FakeBaseModel:
    def __init__(self, **values: Any) -> None:
        for name in type(self).__annotations__:
            setattr(self, name, values[name] if name in values else getattr(type(self), name))


def fake_field(default: Any = None, **constraints: Any) -> Any:
    return default


# ----- fake ROS 2 and Nav2 ---------------------------------------------------------------------


class Vec:
    def __init__(self) -> None:
        self.x = self.y = self.z = 0.0


class Quaternion(Vec):
    def __init__(self) -> None:
        super().__init__()
        self.w = 1.0


class PoseStamped:
    def __init__(self) -> None:
        self.header = types.SimpleNamespace(frame_id="", stamp=None)
        self.pose = types.SimpleNamespace(position=Vec(), orientation=Quaternion())


class PoseWithCovarianceStamped:
    def __init__(self) -> None:
        self.pose = types.SimpleNamespace(pose=types.SimpleNamespace(position=Vec(), orientation=Quaternion()))


class BatteryState:
    POWER_SUPPLY_STATUS_CHARGING = 1
    POWER_SUPPLY_STATUS_DISCHARGING = 2

    def __init__(self, percentage: float = math.nan, power_supply_status: int = 0) -> None:
        self.percentage = percentage
        self.power_supply_status = power_supply_status


class TaskResult(Enum):
    UNKNOWN = 0
    SUCCEEDED = 1
    CANCELED = 2
    FAILED = 3


class FakeNavigator:
    """Stands in for nav2_simple_commander's BasicNavigator: records goals, the test decides the result."""

    def __init__(self, node_name: str = "") -> None:
        self.subscriptions: dict[str, Any] = {}
        self.goals: list[PoseStamped] = []
        self.cancels = 0
        self.complete = False
        self.result = TaskResult.UNKNOWN

    def create_subscription(self, msg_type: Any, topic: str, callback: Any, qos: int) -> None:
        self.subscriptions[topic] = callback

    def get_clock(self):
        return types.SimpleNamespace(now=lambda: types.SimpleNamespace(to_msg=lambda: "stamp"))

    def goToPose(self, pose: PoseStamped) -> bool:
        self.goals.append(pose)
        self.complete = False
        return True

    def isTaskComplete(self) -> bool:
        return self.complete

    def getResult(self) -> TaskResult:
        return self.result

    def cancelTask(self) -> None:
        self.cancels += 1

    def destroy_node(self) -> None:
        return None

    def finish(self, result: TaskResult) -> None:
        self.complete, self.result = True, result


def module(name: str, **attributes: Any) -> types.ModuleType:
    made = types.ModuleType(name)
    for key, value in attributes.items():
        setattr(made, key, value)
    return made


FAKE_MODULES = {
    "paho": module("paho"),
    "paho.mqtt": module("paho.mqtt"),
    "paho.mqtt.client": module(
        "paho.mqtt.client",
        Client=FakeClient,
        CallbackAPIVersion=types.SimpleNamespace(VERSION2=2),
        MQTTMessage=FakeMessage,
    ),
    "fastapi": module("fastapi", FastAPI=FakeFastAPI, HTTPException=FakeHTTPException),
    "fastapi.responses": module("fastapi.responses", FileResponse=object),
    "pydantic": module("pydantic", BaseModel=FakeBaseModel, Field=fake_field),
    "rclpy": module("rclpy", ok=lambda: False, init=lambda args=None: None, shutdown=lambda: None),
    "geometry_msgs": module("geometry_msgs"),
    "geometry_msgs.msg": module(
        "geometry_msgs.msg", PoseStamped=PoseStamped, PoseWithCovarianceStamped=PoseWithCovarianceStamped, Quaternion=Quaternion
    ),
    "sensor_msgs": module("sensor_msgs"),
    "sensor_msgs.msg": module("sensor_msgs.msg", BatteryState=BatteryState),
    "nav2_simple_commander": module("nav2_simple_commander"),
    "nav2_simple_commander.robot_navigator": module(
        "nav2_simple_commander.robot_navigator", BasicNavigator=FakeNavigator, TaskResult=TaskResult
    ),
}
FAKE_MODULES["paho"].mqtt = FAKE_MODULES["paho.mqtt"]
FAKE_MODULES["paho.mqtt"].client = FAKE_MODULES["paho.mqtt.client"]
# Modules that import the fakes above; dropped before and after each test so no other test sees them.
LOADED_WITH_FAKES = ("amr_vda5050.mqtt_link", "amr_vda5050.ros_node", "dashboard.app", "dashboard", "mqtt_feed")


@pytest.fixture
def system(monkeypatch):
    """The three programs connected to one fresh fake broker: dashboard, bridge node, and its navigator."""
    for name, fake in FAKE_MODULES.items():
        monkeypatch.setitem(sys.modules, name, fake)
    for name in LOADED_WITH_FAKES:
        monkeypatch.delitem(sys.modules, name, raising=False)
    for folder in (POC_SHARED, BRIDGE_SRC):
        monkeypatch.syspath_prepend(str(folder))
    BROKER.__init__()

    from amr_vda5050.config import load_bridge_config
    from amr_vda5050.ros_node import AmrVdaNode
    from dashboard import app as dashboard_app

    config = load_bridge_config(POC_SHARED)
    node = AmrVdaNode(config)
    node._link.start()
    feed = dashboard_app.MqttFeed(config, "omnisort/state", "dashboard/metrics")
    app = dashboard_app.create_app(feed=feed, config=config)
    feed.start()
    yield types.SimpleNamespace(
        config=config, node=node, nav=node._navigator, feed=feed, app=app, broker=BROKER, models=dashboard_app
    )
    for name in LOADED_WITH_FAKES:
        sys.modules.pop(name, None)


def vda_messages(broker: FakeBroker, config, kind: str) -> list[dict[str, Any]]:
    return [payload for _, topic, payload, _ in broker.wire if topic == config.topics[kind]]


def send_order(system, stations: list[tuple[float, float, float]]) -> dict[str, Any]:
    body = system.models.AmrOrderIn(stations=[system.models.StationIn(x=x, y=y, theta=t) for x, y, t in stations])
    return system.app.routes[("POST", "/api/amr/orders")](body)


def status(system) -> dict[str, Any]:
    return system.app.routes[("GET", "/api/status")]()


def every_vda_message_is_valid(system) -> None:
    """Every VDA 5050 message the dashboard and the bridge put on the broker passes the official schema."""
    for sender, topic, message, _ in system.broker.wire:
        kind = next((k for k in VDA_KINDS if topic == system.config.topics[k]), None)
        if kind is None or sender == "master-control":  # master-control sends broken messages on purpose
            continue
        assert not schema_errors(kind, message), (kind, message, schema_errors(kind, message))


STATIONS = [(1.0, 2.0, 0.0), (4.5, -1.5, math.pi / 2), (0.0, 0.0, -math.pi)]


# ----- the tests ---------------------------------------------------------------------------------


def test_the_bridge_says_online_and_the_dashboard_sees_it(system):
    assert status(system)["broker_connected"] is True
    assert status(system)["robot_connection"] == "ONLINE"
    retained = json.loads(system.broker.retained[system.config.topics["connection"]])
    assert retained["connectionState"] == "ONLINE"
    every_vda_message_is_valid(system)


def test_a_dashboard_order_reaches_nav2_one_station_at_a_time(system):
    sent = send_order(system, STATIONS)
    orders = vda_messages(system.broker, system.config, "order")
    assert orders == [sent]
    assert not schema_errors("order", sent)

    for index, (x, y, theta) in enumerate(STATIONS):
        system.node._step()  # bridge hands the next station to Nav2
        assert len(system.nav.goals) == index + 1, "one goal per station, sent only after the last one finished"
        goal = system.nav.goals[-1]
        assert goal.header.frame_id == "map"
        assert (goal.pose.position.x, goal.pose.position.y) == (x, y)
        yaw = 2.0 * math.atan2(goal.pose.orientation.z, goal.pose.orientation.w)
        assert math.isclose(math.remainder(yaw - theta, math.tau), 0.0, abs_tol=1e-9)
        system.node._step()  # goal still running: nothing new is sent
        assert len(system.nav.goals) == index + 1
        system.nav.finish(TaskResult.SUCCEEDED)
        system.node._step()  # bridge marks the node passed and publishes the state
        state = status(system)["robot"]
        assert state is not None
        last_state = vda_messages(system.broker, system.config, "state")[-1]
        assert last_state["lastNodeId"] == sent["nodes"][index]["nodeId"]
        assert last_state["lastNodeSequenceId"] == sent["nodes"][index]["sequenceId"]

    final = vda_messages(system.broker, system.config, "state")[-1]
    assert final["nodeStates"] == [] and final["edgeStates"] == []
    assert final["driving"] is False
    system.node._step()
    assert len(system.nav.goals) == len(STATIONS), "no goal after the order is done"
    every_vda_message_is_valid(system)


def test_pose_and_battery_from_ros_reach_the_dashboard(system):
    pose = PoseWithCovarianceStamped()
    pose.pose.pose.position.x, pose.pose.pose.position.y = 3.0, -2.0
    pose.pose.pose.orientation.z, pose.pose.pose.orientation.w = math.sin(0.25), math.cos(0.25)  # yaw 0.5 rad
    system.nav.subscriptions["/amcl_pose"](pose)
    system.nav.subscriptions["/battery_state"](BatteryState(0.8, BatteryState.POWER_SUPPLY_STATUS_CHARGING))
    system.node._bridge.publish_state()

    robot = status(system)["robot"]
    assert robot["position"]["x"] == 3.0 and robot["position"]["y"] == -2.0
    assert math.isclose(robot["position"]["theta"], 0.5)
    assert robot["position"]["localized"] is True
    assert math.isclose(robot["battery_percent"], 80.0)
    assert robot["errors"] == [], "the 'no battery reading yet' warning is cleared by the first reading"
    every_vda_message_is_valid(system)


def test_a_battery_without_a_reading_shows_a_warning_not_zero(system):
    system.nav.subscriptions["/battery_state"](BatteryState(math.nan))
    system.node._bridge.publish_state()
    errors = status(system)["robot"]["errors"]
    assert [e["errorType"] for e in errors] == ["batteryUnknown"]
    every_vda_message_is_valid(system)


def test_cancel_order_from_master_control_stops_nav2_and_clears_the_order(system):
    send_order(system, STATIONS)
    system.node._step()
    assert len(system.nav.goals) == 1
    master = FakeClient(2, client_id="master-control")
    master.loop_start()
    instant = {
        "headerId": 1,
        "timestamp": "2026-11-29T05:00:00.000Z",
        "version": "3.0.0",
        "manufacturer": system.config.manufacturer,
        "serialNumber": system.config.serial_number,
        "actions": [{"actionId": "cancel-1", "actionType": "cancelOrder", "blockingType": "NONE"}],
    }
    assert not schema_errors("instantActions", instant)
    master.publish(system.config.topics["instantActions"], json.dumps(instant), qos=1)

    system.node._step()
    assert system.nav.cancels == 1
    state = vda_messages(system.broker, system.config, "state")[-1]
    assert state["nodeStates"] == [] and state["driving"] is False
    assert state["instantActionStates"][-1]["actionStatus"] == "FINISHED"
    system.node._step()
    assert len(system.nav.goals) == 1, "no goal is started after a cancel"
    send_order(system, STATIONS[:1])  # a new order is taken again
    system.node._step()
    assert len(system.nav.goals) == 2
    every_vda_message_is_valid(system)


def test_a_failed_goal_ends_the_order_with_a_critical_error(system):
    send_order(system, STATIONS)
    system.node._step()
    system.nav.finish(TaskResult.FAILED)
    system.node._step()
    errors = status(system)["robot"]["errors"]
    assert [(e["errorType"], e["errorLevel"]) for e in errors if e["errorType"] == "navigationError"] == [
        ("navigationError", "CRITICAL")
    ]
    system.node._step()
    assert len(system.nav.goals) == 1, "the bridge does not retry; the mission node owns retries"
    every_vda_message_is_valid(system)


def test_a_second_order_while_one_runs_is_refused_and_shown(system):
    send_order(system, STATIONS)
    system.node._step()
    send_order(system, STATIONS[:1])
    errors = status(system)["robot"]["errors"]
    assert any(e["errorType"] == "orderError" and "still running" in e["errorDescription"] for e in errors)
    assert len(system.nav.goals) == 1
    every_vda_message_is_valid(system)


def test_clean_shutdown_leaves_offline_and_a_crash_leaves_connection_broken(system):
    connection = system.config.topics["connection"]
    system.node.shutdown()
    assert json.loads(system.broker.retained[connection])["connectionState"] == "OFFLINE"
    assert status(system)["robot_connection"] == "OFFLINE"

    from amr_vda5050.ros_node import AmrVdaNode

    second = AmrVdaNode(system.config)  # a new run: ONLINE replaces the retained OFFLINE
    second._link.start()
    assert status(system)["robot_connection"] == "ONLINE"
    system.broker.drop(second._link._client)  # killed without a goodbye
    assert json.loads(system.broker.retained[connection])["connectionState"] == "CONNECTION_BROKEN"
    assert status(system)["robot_connection"] == "CONNECTION_BROKEN"
    every_vda_message_is_valid(system)


def test_the_dashboard_and_bridge_connect_to_the_same_broker(system):
    expected = (system.config.broker_host, system.config.broker_port)
    assert system.node._link._client.address == expected
    assert system.feed._client.address == expected


# ----- what this test found (fixed in amr_vda5050/messages.py) ------------------------------------


def test_a_dashboard_heading_past_pi_is_sent_as_the_same_heading_inside_the_schema_range(system):
    # The dashboard accepts theta from -2 pi to 2 pi; order.schema allows -3.14159265359 to 3.14159265359.
    # 4.0 rad used to go out unchanged: an invalid order, and the bridge copied it into an invalid state.
    sent = send_order(system, [(1.0, 1.0, 4.0), (2.0, 2.0, -5.0)])
    assert not schema_errors("order", sent)
    thetas = [node["nodePosition"]["theta"] for node in sent["nodes"]]
    assert thetas == pytest.approx([4.0 - math.tau, -5.0 + math.tau])
    system.node._step()
    goal = system.nav.goals[-1]
    yaw = 2.0 * math.atan2(goal.pose.orientation.z, goal.pose.orientation.w)
    assert math.isclose(math.remainder(yaw - 4.0, math.tau), 0.0, abs_tol=1e-9), "same heading on the robot"
    every_vda_message_is_valid(system)


def _master_publish(system, kind: str, message: dict[str, Any]) -> None:
    master = FakeClient(2, client_id="master-control")
    master.loop_start()
    master.publish(system.config.topics[kind], json.dumps(message), qos=1)


def test_an_order_with_theta_outside_the_schema_range_is_refused(system):
    from amr_vda5050.messages import HeaderCounter, Pose, build_order

    order = build_order(HeaderCounter(), system.config, "master-1", 0, [Pose(1.0, 1.0)])
    order["nodes"][0]["nodePosition"]["theta"] = 4.0
    assert schema_errors("order", order), "the official schema refuses it too"
    _master_publish(system, "order", order)
    system.node._step()
    assert system.nav.goals == []
    errors = status(system)["robot"]["errors"]
    assert any(e["errorType"] == "orderError" and "theta" in e["errorDescription"] for e in errors)
    every_vda_message_is_valid(system)


def test_an_instant_action_that_is_not_blocking_type_none_is_refused(system):
    send_order(system, STATIONS)
    system.node._step()
    instant = {
        "headerId": 1,
        "timestamp": "2026-11-29T05:00:00.000Z",
        "version": "3.0.0",
        "manufacturer": system.config.manufacturer,
        "serialNumber": system.config.serial_number,
        "actions": [{"actionId": "cancel-1", "actionType": "cancelOrder", "blockingType": "HARD"}],
    }
    assert schema_errors("instantActions", instant), "instantActions.schema: blockingType is always NONE"
    _master_publish(system, "instantActions", instant)
    system.node._step()
    assert system.nav.cancels == 0, "a message outside the contract does not cancel the order"
    errors = status(system)["robot"]["errors"]
    assert any(e["errorType"] == "instantActionError" and "blockingType" in e["errorDescription"] for e in errors)
