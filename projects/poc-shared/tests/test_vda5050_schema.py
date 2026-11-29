"""Schema tests for the VDA 5050 3.0.0 bridge (card B6).

Every message the bridge builds is checked against the official JSON schemas from
VDA5050/VDA5050 at tag 3.0.0, saved unchanged in tests/data/vda5050-3.0.0/.
One note: the official order.schema has one trailing comma (invalid strict JSON). The loader below
removes trailing commas before a closing brace or bracket and says so; the file itself is not edited.

Run from projects/poc-shared:
    python3 -m pytest tests/test_vda5050_schema.py -q
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator, validators

HERE = Path(__file__).resolve().parent
POC_SHARED = HERE.parent
SCHEMA_DIR = HERE / "data" / "vda5050-3.0.0"
ROS_SRC = POC_SHARED.parent / "poc2-intralogistics-amr" / "ros2_ws" / "src" / "amr_vda5050"
sys.path.insert(0, str(ROS_SRC))

from amr_vda5050 import messages as m  # noqa: E402
from amr_vda5050.bridge import VdaBridge  # noqa: E402
from amr_vda5050.config import _check_topic_word, load_bridge_config  # noqa: E402

TRAILING_COMMA = re.compile(r",(\s*[}\]])")


def load_official(name: str) -> dict[str, Any]:
    text = (SCHEMA_DIR / f"{name}.schema").read_text(encoding="utf-8")
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return json.loads(TRAILING_COMMA.sub(r"\1", text))


def validator_for(name: str) -> Draft202012Validator:
    schema = load_official(name)
    validators.validator_for(schema).check_schema(schema)
    return Draft202012Validator(schema)


def assert_valid(name: str, message: dict[str, Any]) -> None:
    errors = sorted(validator_for(name).iter_errors(message), key=lambda e: list(e.path))
    assert not errors, [f"{'/'.join(map(str, e.path))}: {e.message}" for e in errors]


@pytest.fixture(scope="module")
def config():
    return load_bridge_config(POC_SHARED)


class Recorder:
    """A fake publish function that keeps every message, so tests can read what the bridge sent."""

    def __init__(self) -> None:
        self.sent: list[tuple[str, dict[str, Any], bool]] = []

    def __call__(self, topic: str, payload: dict[str, Any], retain: bool) -> None:
        self.sent.append((topic, payload, retain))

    def last_state(self) -> dict[str, Any]:
        return [payload for topic, payload, _ in self.sent if topic.endswith("/state")][-1]


def order_bytes(config, order_id: str, update: int, stations: list[m.Pose]) -> bytes:
    message = m.build_order(m.HeaderCounter(), config, order_id, update, stations)
    return json.dumps(message).encode("utf-8")


# ----- contract checks against the official schemas -------------------------------------


def test_mandatory_fields_match_the_official_schemas():
    order_required = load_official("order")["required"]
    instant_required = load_official("instantActions")["required"]
    state_required = load_official("state")["required"]
    assert set(m.ORDER_REQUIRED) == set(order_required)
    assert set(m.INSTANT_ACTIONS_REQUIRED) == set(instant_required)
    assert len(order_required) == 9
    assert len(state_required) == 18


def test_schema_files_are_the_official_3_0_0_files():
    for name in ("order", "instantActions", "state", "connection"):
        schema = load_official(name)
        assert schema["$schema"] == "https://json-schema.org/draft/2020-12/schema", name
        assert schema["type"] == "object", name


def test_built_orders_validate(config):
    one = m.build_order(m.HeaderCounter(), config, "order-1", 0, [m.Pose(2.0, 1.0)])
    three = m.build_order(
        m.HeaderCounter(), config, "order-2", 3, [m.Pose(2.0, 1.0, 0.0), m.Pose(5.0, 1.0, 1.57), m.Pose(0.5, 0.5)]
    )
    assert_valid("order", one)
    assert_valid("order", three)
    assert [node["sequenceId"] for node in three["nodes"]] == [0, 2, 4]
    assert [edge["sequenceId"] for edge in three["edges"]] == [1, 3]
    assert one["edges"] == []


def test_built_connection_messages_validate(config):
    counter = m.HeaderCounter()
    for state in m.CONNECTION_STATES:
        assert_valid("connection", m.build_connection(counter, config, state))
    with pytest.raises(ValueError):
        m.build_connection(counter, config, "SLEEPING")


def test_built_state_messages_validate(config):
    status = m.RobotStatus(
        order_id="order-9",
        order_update_id=2,
        last_node_id="station-1",
        last_node_sequence_id=0,
        node_states=[{"nodeId": "station-2", "sequenceId": 2, "released": True}],
        edge_states=[{"edgeId": "edge-1", "sequenceId": 1, "released": True}],
        driving=True,
        state_of_charge=87.5,
        charging=False,
        errors=[m.make_error("orderError", "WARNING", "example")],
        position=m.Pose(1.0, 2.0, 0.5),
        localized=True,
    )
    state = m.build_state(m.HeaderCounter(), config, status)
    assert_valid("state", state)
    assert state["mobileRobotPosition"]["localized"] is True
    assert state["safetyState"] == {"activeEmergencyStop": "NONE", "fieldViolation": False}
    idle = m.build_state(m.HeaderCounter(), config, m.RobotStatus())
    assert_valid("state", idle)
    assert "mobileRobotPosition" not in idle


def test_header_counter_counts_up_and_headers_are_correct(config):
    counter = m.HeaderCounter()
    numbers = [counter.next() for _ in range(3)]
    assert numbers == [1, 2, 3]
    header = m.base_header(counter, config)
    assert header["headerId"] == 4
    assert header["version"] == "3.0.0"
    assert header["manufacturer"] == config.manufacturer
    assert header["timestamp"].endswith("Z")


# ----- the bridge, end to end without a broker ------------------------------------------


def test_online_and_will_messages_are_retained_connection_messages(config):
    recorder = Recorder()
    bridge = VdaBridge(config, recorder)
    bridge.announce_online()
    topic, payload, retain = recorder.sent[-1]
    assert topic == config.topics["connection"]
    assert retain is True
    assert payload["connectionState"] == "ONLINE"
    assert_valid("connection", payload)
    assert_valid("connection", bridge.connection_will())
    # VDA 5050 3.0.0: the last will is CONNECTION_BROKEN; OFFLINE is the orderly goodbye we send ourselves
    assert bridge.connection_will()["connectionState"] == "CONNECTION_BROKEN"
    goodbye = bridge.connection_goodbye()
    assert_valid("connection", goodbye)
    assert goodbye["connectionState"] == "OFFLINE"
    assert goodbye["headerId"] == payload["headerId"] + 1  # same connection-topic counter as ONLINE


def test_valid_order_is_accepted_and_visited_in_turn(config):
    recorder = Recorder()
    bridge = VdaBridge(config, recorder)
    stations = [m.Pose(2.0, 1.0), m.Pose(5.0, 1.0, 0.0)]
    bridge.handle_message(config.topics["order"], order_bytes(config, "order-1", 0, stations))

    assert_valid("state", recorder.last_state())
    assert recorder.last_state()["orderId"] == "order-1"
    assert recorder.last_state()["errors"] == []
    first = bridge.take_next_goal()
    assert first is not None and first.node_id == "station-1"
    assert bridge.take_next_goal() is None  # the same goal is never handed out twice

    assert bridge.on_goal_reached("station-1") is True
    state = recorder.last_state()
    assert_valid("state", state)
    assert state["lastNodeId"] == "station-1"
    assert [node["nodeId"] for node in state["nodeStates"]] == ["station-2"]
    assert state["driving"] is True

    assert bridge.on_goal_reached("station-2") is True
    state = recorder.last_state()
    assert_valid("state", state)
    assert state["nodeStates"] == [] and state["edgeStates"] == []
    assert state["driving"] is False


def test_goal_for_the_wrong_node_is_ignored(config):
    bridge = VdaBridge(config, Recorder())
    bridge.handle_message(config.topics["order"], order_bytes(config, "order-1", 0, [m.Pose(1.0, 1.0)]))
    assert bridge.on_goal_reached("station-9") is False


def test_order_update_needs_a_higher_order_update_id(config):
    recorder = Recorder()
    bridge = VdaBridge(config, recorder)
    bridge.handle_message(config.topics["order"], order_bytes(config, "order-1", 1, [m.Pose(1.0, 1.0)]))
    bridge.handle_message(config.topics["order"], order_bytes(config, "order-1", 1, [m.Pose(3.0, 1.0)]))
    state = recorder.last_state()
    assert_valid("state", state)
    assert [e["errorType"] for e in state["errors"]] == ["orderUpdateError"]
    bridge.handle_message(config.topics["order"], order_bytes(config, "order-1", 2, [m.Pose(3.0, 1.0)]))
    assert recorder.last_state()["errors"] == []
    assert recorder.last_state()["orderUpdateId"] == 2


def test_second_order_is_refused_while_one_is_running(config):
    recorder = Recorder()
    bridge = VdaBridge(config, recorder)
    bridge.handle_message(config.topics["order"], order_bytes(config, "order-1", 0, [m.Pose(1.0, 1.0)]))
    bridge.handle_message(config.topics["order"], order_bytes(config, "order-2", 0, [m.Pose(2.0, 2.0)]))
    state = recorder.last_state()
    assert_valid("state", state)
    assert state["orderId"] == "order-1"
    assert state["errors"][0]["errorType"] == "orderError"
    assert "still running" in state["errors"][0]["errorDescription"]


def test_order_with_wrong_version_or_missing_field_is_refused(config):
    recorder = Recorder()
    bridge = VdaBridge(config, recorder)
    wrong = json.loads(order_bytes(config, "order-1", 0, [m.Pose(1.0, 1.0)]))
    wrong["version"] = "2.0.0"
    bridge.handle_message(config.topics["order"], json.dumps(wrong).encode())
    assert "version must be" in recorder.last_state()["errors"][0]["errorDescription"]
    assert_valid("state", recorder.last_state())

    missing = json.loads(order_bytes(config, "order-2", 0, [m.Pose(1.0, 1.0)]))
    del missing["edges"]
    bridge.handle_message(config.topics["order"], json.dumps(missing).encode())
    assert "edges" in recorder.last_state()["errors"][0]["errorDescription"]


def test_order_with_node_actions_is_refused_not_faked(config):
    recorder = Recorder()
    bridge = VdaBridge(config, recorder)
    message = json.loads(order_bytes(config, "order-1", 0, [m.Pose(1.0, 1.0)]))
    message["nodes"][0]["actions"] = [{"actionId": "a1", "actionType": "pick", "blockingType": "NONE"}]
    bridge.handle_message(config.topics["order"], json.dumps(message).encode())
    state = recorder.last_state()
    assert_valid("state", state)
    assert "not supported" in state["errors"][0]["errorDescription"]
    assert bridge.take_next_goal() is None


def test_invalid_json_is_reported_and_never_raises(config):
    recorder = Recorder()
    bridge = VdaBridge(config, recorder)
    bridge.handle_message(config.topics["order"], b"{not json")
    state = recorder.last_state()
    assert_valid("state", state)
    assert state["errors"][0]["errorType"] == "messageError"


def test_cancel_and_stop_instant_actions(config):
    recorder = Recorder()
    bridge = VdaBridge(config, recorder)
    bridge.handle_message(config.topics["order"], order_bytes(config, "order-1", 0, [m.Pose(1.0, 1.0)]))
    instant = {
        "headerId": 1,
        "timestamp": "2026-11-05T06:00:00.000Z",
        "version": "3.0.0",
        "manufacturer": config.manufacturer,
        "serialNumber": config.serial_number,
        "actions": [
            {"actionType": "cancelOrder", "actionId": "c1", "blockingType": "NONE"},
            {"actionType": "startPause", "actionId": "p1", "blockingType": "NONE"},
            {"actionType": "initPosition", "actionId": "i1", "blockingType": "NONE"},
        ],
    }
    assert_valid("instantActions", instant)
    bridge.handle_message(config.topics["instantActions"], json.dumps(instant).encode())
    state = recorder.last_state()
    assert_valid("state", state)
    statuses = {a["actionId"]: a["actionStatus"] for a in state["instantActionStates"]}
    assert statuses == {"c1": "FINISHED", "p1": "FINISHED", "i1": "FAILED"}
    assert state["nodeStates"] == [] and state["orderId"] == "order-1"
    assert bridge.take_cancel_request() is True and bridge.take_cancel_request() is False
    assert bridge.take_pause_request() is True and bridge.take_pause_request() is False


def instant_bytes(config, header_id: int, action_type: str, action_id: str) -> bytes:
    message = {
        "headerId": header_id,
        "timestamp": "2026-11-05T06:00:00.000Z",
        "version": "3.0.0",
        "manufacturer": config.manufacturer,
        "serialNumber": config.serial_number,
        "actions": [{"actionType": action_type, "actionId": action_id, "blockingType": "NONE"}],
    }
    assert_valid("instantActions", message)
    return json.dumps(message).encode()


def test_start_pause_pauses_and_keeps_the_order(config):
    """VDA 5050 3.0.0 section 6.2.3: startPause "Activates the pause mode"; the state reports paused true."""
    recorder = Recorder()
    bridge = VdaBridge(config, recorder)
    bridge.handle_message(config.topics["order"], order_bytes(config, "order-1", 0, [m.Pose(1.0, 1.0), m.Pose(2.0, 2.0)]))
    assert bridge.take_next_goal().node_id == "station-1"
    bridge.handle_message(config.topics["instantActions"], instant_bytes(config, 1, "startPause", "p1"))
    state = recorder.last_state()
    assert_valid("state", state)
    assert state["paused"] is True and state["driving"] is False
    assert [n["nodeId"] for n in state["nodeStates"]] == ["station-1", "station-2"]  # the order is kept
    assert state["instantActionStates"][-1] == {"actionId": "p1", "actionType": "startPause", "actionStatus": "FINISHED"}
    assert bridge.take_pause_request() is True and bridge.take_pause_request() is False  # ROS side stops once
    assert bridge.take_next_goal() is None  # no station is handed out while paused
    assert bridge.take_cancel_request() is False  # a pause is not a cancel


def test_stop_pause_resumes_the_same_station(config):
    """VDA 5050 3.0.0 section 6.2.3: stopPause "Deactivates the pause mode. Movement ... will be resumed"."""
    recorder = Recorder()
    bridge = VdaBridge(config, recorder)
    bridge.handle_message(config.topics["order"], order_bytes(config, "order-1", 0, [m.Pose(1.0, 1.0), m.Pose(2.0, 2.0)]))
    assert bridge.take_next_goal().node_id == "station-1"
    bridge.handle_message(config.topics["instantActions"], instant_bytes(config, 1, "startPause", "p1"))
    bridge.take_pause_request()
    bridge.handle_message(config.topics["instantActions"], instant_bytes(config, 2, "stopPause", "r1"))
    state = recorder.last_state()
    assert_valid("state", state)
    assert state["paused"] is False and state["driving"] is True
    assert state["instantActionStates"][-1]["actionStatus"] == "FINISHED"
    goal = bridge.take_next_goal()
    assert goal is not None and goal.node_id == "station-1"  # the interrupted station is sent again
    assert bridge.take_next_goal() is None  # and only once


def test_order_finishes_after_pause_and_resume(config):
    recorder = Recorder()
    bridge = VdaBridge(config, recorder)
    bridge.handle_message(config.topics["order"], order_bytes(config, "order-1", 0, [m.Pose(1.0, 1.0), m.Pose(2.0, 2.0)]))
    assert bridge.on_goal_reached(bridge.take_next_goal().node_id) is True
    bridge.handle_message(config.topics["instantActions"], instant_bytes(config, 1, "startPause", "p1"))
    bridge.handle_message(config.topics["instantActions"], instant_bytes(config, 2, "startPause", "p2"))  # twice: still one stop
    assert bridge.take_pause_request() is True and bridge.take_pause_request() is False
    bridge.handle_message(config.topics["instantActions"], instant_bytes(config, 3, "stopPause", "r1"))
    goal = bridge.take_next_goal()
    assert goal.node_id == "station-2"
    assert bridge.on_goal_reached(goal.node_id) is True
    state = recorder.last_state()
    assert_valid("state", state)
    assert state["nodeStates"] == [] and state["lastNodeId"] == "station-2"
    assert state["driving"] is False and state["paused"] is False
    assert state["errors"] == []


def test_stop_pause_without_a_pause_changes_nothing(config):
    recorder = Recorder()
    bridge = VdaBridge(config, recorder)
    bridge.handle_message(config.topics["order"], order_bytes(config, "order-1", 0, [m.Pose(1.0, 1.0)]))
    assert bridge.take_next_goal() is not None
    bridge.handle_message(config.topics["instantActions"], instant_bytes(config, 1, "stopPause", "r1"))
    state = recorder.last_state()
    assert state["paused"] is False and state["driving"] is True
    assert bridge.take_next_goal() is None  # the running goal is not sent a second time
    assert bridge.take_pause_request() is False


def test_order_received_while_paused_waits_for_resume(config):
    recorder = Recorder()
    bridge = VdaBridge(config, recorder)
    bridge.handle_message(config.topics["instantActions"], instant_bytes(config, 1, "startPause", "p1"))
    bridge.handle_message(config.topics["order"], order_bytes(config, "order-1", 0, [m.Pose(1.0, 1.0)]))
    state = recorder.last_state()
    assert_valid("state", state)
    assert state["paused"] is True and state["driving"] is False and len(state["nodeStates"]) == 1
    assert bridge.take_next_goal() is None
    bridge.handle_message(config.topics["instantActions"], instant_bytes(config, 2, "stopPause", "r1"))
    assert bridge.take_next_goal().node_id == "station-1"


def test_failed_goal_stops_the_order_with_a_critical_error(config):
    recorder = Recorder()
    bridge = VdaBridge(config, recorder)
    bridge.handle_message(config.topics["order"], order_bytes(config, "order-1", 0, [m.Pose(1.0, 1.0), m.Pose(2.0, 2.0)]))
    assert bridge.take_next_goal() is not None
    bridge.on_goal_failed("station-1", "planner found no path")
    state = recorder.last_state()
    assert_valid("state", state)
    assert state["errors"][-1]["errorLevel"] == "CRITICAL"
    assert state["nodeStates"] == [] and state["driving"] is False


def test_pose_battery_and_warnings_reach_the_state(config):
    recorder = Recorder()
    bridge = VdaBridge(config, recorder)
    bridge.on_pose(1.5, -0.25, 0.1, localized=True)
    bridge.on_battery(55.0, charging=True)
    bridge.set_warning("batteryUnknown", "no battery reading yet")
    bridge.publish_state()
    state = recorder.last_state()
    assert_valid("state", state)
    assert state["mobileRobotPosition"] == {"x": 1.5, "y": -0.25, "theta": 0.1, "mapId": "map", "localized": True}
    assert state["powerSupply"] == {"stateOfCharge": 55.0, "charging": True}
    assert state["errors"][0]["errorType"] == "batteryUnknown"
    bridge.set_warning("batteryUnknown", None)
    assert bridge.snapshot()["errors"] == []
    with pytest.raises(ValueError):
        bridge.on_battery(120.0, charging=False)


# ----- configuration --------------------------------------------------------------------


def test_topics_are_filled_from_the_contract(config):
    assert set(config.topics) == {"order", "instantActions", "state", "connection"}
    for topic in config.topics.values():
        assert "<" not in topic and config.manufacturer in topic and config.serial_number in topic
    assert config.topics["state"].endswith("/state")
    assert 1883 == config.broker_port


def test_bad_topic_words_are_refused():
    assert _check_topic_word("serial_number", "amr-01") == "amr-01"
    for bad in ("a/b", "a+b", "a#", ""):
        with pytest.raises(ValueError):
            _check_topic_word("serial_number", bad)


def test_headers_for_every_message_are_numbers_not_text(config):
    recorder = Recorder()
    bridge = VdaBridge(config, recorder)
    bridge.announce_online()
    bridge.publish_state()
    for _, payload, _ in recorder.sent:
        assert isinstance(payload["headerId"], int)


# ----- Q27 conformance sweep: one test per gap found against the official 3.0.0 schemas ------------------------


def order_dict(config, order_id: str = "order-1", update_id: int = 0) -> dict:
    return json.loads(order_bytes(config, order_id, update_id, [m.Pose(1.0, 1.0), m.Pose(2.0, 2.0)]))


@pytest.mark.parametrize(
    "path, bad_value, word",
    [
        (("nodes", 0, "released"), "false", "true or false"),  # bool("false") is True: a horizon node would be driven
        (("nodes", 0, "sequenceId"), "0", "integer"),
        (("nodes", 0, "sequenceId"), -2, "0 or more"),  # order.schema sequenceId minimum 0
        (("orderUpdateId",), 1.5, "integer"),
        (("orderUpdateId",), True, "integer"),  # JSON true is not an integer
        (("orderId",), 7, "string"),
        (("headerId",), "1", "integer"),
        (("nodes", 0, "nodePosition", "x"), "1.0", "number"),
        (("edges", 0, "released"), 1, "true or false"),
    ],
)
def test_order_fields_must_have_their_schema_type(config, path, bad_value, word):
    message = order_dict(config)
    target = message
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = bad_value
    assert list(validator_for("order").iter_errors(message)), "the official schema refuses this too"
    recorder = Recorder()
    bridge = VdaBridge(config, recorder)
    bridge.handle_message(config.topics["order"], json.dumps(message).encode())
    state = recorder.last_state()
    assert_valid("state", state)
    assert state["nodeStates"] == [] and state["orderId"] == ""
    assert state["errors"][-1]["errorType"] == "orderError" and word in state["errors"][-1]["errorDescription"]
    assert bridge.take_next_goal() is None


@pytest.mark.parametrize("field, value", [("serialNumber", "amr-99"), ("manufacturer", "someone-else")])
def test_messages_for_another_robot_are_refused(config, field, value):
    recorder = Recorder()
    bridge = VdaBridge(config, recorder)
    message = order_dict(config)
    message[field] = value
    bridge.handle_message(config.topics["order"], json.dumps(message).encode())
    state = recorder.last_state()
    assert_valid("state", state)
    assert state["nodeStates"] == [] and "this robot is" in state["errors"][-1]["errorDescription"]
    instant = json.loads(instant_bytes(config, 1, "startPause", "p1"))
    instant[field] = value
    bridge.handle_message(config.topics["instantActions"], json.dumps(instant).encode())
    state = recorder.last_state()
    assert state["paused"] is False and state["instantActionStates"] == []
    assert state["errors"][-1]["errorType"] == "instantActionError"


def test_node_on_another_map_is_refused(config):
    recorder = Recorder()
    bridge = VdaBridge(config, recorder)
    message = order_dict(config)
    message["nodes"][1]["nodePosition"]["mapId"] = "hall-2"
    assert_valid("order", message)  # valid VDA 5050, but not a map this robot has
    bridge.handle_message(config.topics["order"], json.dumps(message).encode())
    state = recorder.last_state()
    assert_valid("state", state)
    assert state["nodeStates"] == [] and "hall-2" in state["errors"][-1]["errorDescription"]


def test_order_rejections_name_the_order_and_update_id(config):
    """order.schema orderUpdateId: "If an order update is rejected, this field shall be passed in the rejection message"."""
    recorder = Recorder()
    bridge = VdaBridge(config, recorder)
    bridge.handle_message(config.topics["order"], json.dumps(order_dict(config, "order-1", 3)).encode())
    bridge.handle_message(config.topics["order"], json.dumps(order_dict(config, "order-1", 2)).encode())
    state = recorder.last_state()
    assert_valid("state", state)
    error = state["errors"][-1]
    assert error["errorType"] == "orderUpdateError"
    assert error["errorReferences"] == [
        {"referenceKey": "orderId", "referenceValue": "order-1"},
        {"referenceKey": "orderUpdateId", "referenceValue": "2"},
    ]
    bad = order_dict(config, "order-9", 0)
    bad["version"] = "2.1.0"
    bridge.handle_message(config.topics["order"], json.dumps(bad).encode())
    refs = recorder.last_state()["errors"][-1]["errorReferences"]
    assert {"referenceKey": "orderId", "referenceValue": "order-9"} in refs


def test_failed_goal_error_names_the_node(config):
    recorder = Recorder()
    bridge = VdaBridge(config, recorder)
    bridge.handle_message(config.topics["order"], json.dumps(order_dict(config)).encode())
    bridge.on_goal_failed(bridge.take_next_goal().node_id, "planner found no path")
    state = recorder.last_state()
    assert_valid("state", state)
    assert state["errors"][-1]["errorReferences"] == [{"referenceKey": "nodeId", "referenceValue": "station-1"}]


def test_unsupported_instant_actions_keep_one_warning_not_one_per_action(config):
    recorder = Recorder()
    bridge = VdaBridge(config, recorder)
    for number in range(50):  # a fleet manager that keeps asking for something this robot cannot do
        bridge.handle_message(config.topics["instantActions"], instant_bytes(config, number + 1, "initPosition", f"i{number}"))
    state = recorder.last_state()
    assert_valid("state", state)
    warnings = [e for e in state["errors"] if e["errorType"] == "instantActionError"]
    assert len(warnings) == 1 and warnings[0]["errorReferences"][0]["referenceValue"] == "i49"
    assert len(state["instantActionStates"]) == 50  # every FAILED action is still reported, until cleared


def test_clear_instant_actions_empties_the_list(config):
    """state.schema: instant action states "are kept in the state until restart or action clearInstantActions is executed"."""
    recorder = Recorder()
    bridge = VdaBridge(config, recorder)
    bridge.handle_message(config.topics["instantActions"], instant_bytes(config, 1, "initPosition", "i1"))
    bridge.handle_message(config.topics["instantActions"], instant_bytes(config, 2, "startPause", "p1"))
    bridge.handle_message(config.topics["instantActions"], instant_bytes(config, 3, "clearInstantActions", "c1"))
    state = recorder.last_state()
    assert_valid("state", state)
    assert state["instantActionStates"] == [{"actionId": "c1", "actionType": "clearInstantActions", "actionStatus": "FINISHED"}]
    assert [e for e in state["errors"] if e["errorType"] == "instantActionError"] == []
    assert state["paused"] is True  # clearing the list does not undo the pause itself


def test_bad_json_warning_is_cleared_by_the_next_accepted_order(config):
    recorder = Recorder()
    bridge = VdaBridge(config, recorder)
    bridge.handle_message(config.topics["order"], b"{not json")
    assert recorder.last_state()["errors"][0]["errorType"] == "messageError"
    bridge.handle_message(config.topics["order"], json.dumps(order_dict(config)).encode())
    state = recorder.last_state()
    assert_valid("state", state)
    assert state["errors"] == []
