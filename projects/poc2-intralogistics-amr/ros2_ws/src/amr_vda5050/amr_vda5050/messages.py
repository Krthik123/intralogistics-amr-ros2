"""Build and check the VDA 5050 3.0.0 messages the bridge sends and receives.

Every outgoing message has the same header: headerId (counts up), timestamp (UTC),
version "3.0.0", manufacturer and serialNumber. The field names are the official ones
from VDA5050/VDA5050 tag 3.0.0 (json_schemas/*.schema). The tests in
projects/poc-shared/tests/test_vda5050_schema.py check every built message against those schemas.
"""

from __future__ import annotations

import math
import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Iterable, Sequence

from .config import BridgeConfig

VDA_VERSION = "3.0.0"
MAP_ID = "map"  # one map for the POC warehouse; the official schema makes mapId mandatory
THETA_LIMIT = 3.14159265359  # order.schema and state.schema: theta "minimum": -3.14159265359, "maximum": 3.14159265359
INSTANT_BLOCKING_TYPE = "NONE"  # instantActions.schema: "The blocking type of an instant action is always NONE"
CONNECTION_STATES = ("ONLINE", "OFFLINE", "HIBERNATING", "CONNECTION_BROKEN")  # official 3.0.0 enum, see connection.schema
ORDER_REQUIRED = (
    "headerId",
    "timestamp",
    "version",
    "manufacturer",
    "serialNumber",
    "orderId",
    "orderUpdateId",
    "nodes",
    "edges",
)
INSTANT_ACTIONS_REQUIRED = ("headerId", "timestamp", "version", "manufacturer", "serialNumber", "actions")
ACTION_REQUIRED = ("actionId", "actionType", "blockingType")
ERROR_LEVELS = ("WARNING", "URGENT", "CRITICAL", "FATAL")


class HeaderCounter:
    """Counts headerId values: 1, 2, 3 ... Thread-safe, because the MQTT thread and the API thread both send."""

    def __init__(self) -> None:
        self._last = 0
        self._lock = threading.Lock()

    def next(self) -> int:
        with self._lock:
            self._last += 1
            return self._last


def now_iso(clock: datetime | None = None) -> str:
    """Return a UTC time like 2026-11-05T06:00:00.000Z (ISO 8601, milliseconds)."""
    moment = clock or datetime.now(timezone.utc)
    return moment.astimezone(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def base_header(counter: HeaderCounter, config: BridgeConfig, clock: datetime | None = None) -> dict[str, Any]:
    """The five fields every VDA 5050 message starts with."""
    return {
        "headerId": counter.next(),
        "timestamp": now_iso(clock),
        "version": VDA_VERSION,
        "manufacturer": config.manufacturer,
        "serialNumber": config.serial_number,
    }


def build_connection(
    counter: HeaderCounter, config: BridgeConfig, connection_state: str, clock: datetime | None = None
) -> dict[str, Any]:
    """The connection message: ONLINE when connected, OFFLINE on an orderly stop, CONNECTION_BROKEN as the last will."""
    if connection_state not in CONNECTION_STATES:
        raise ValueError(f"connectionState must be one of {CONNECTION_STATES}, got {connection_state!r}")
    message = base_header(counter, config, clock)
    message["connectionState"] = connection_state
    return message


def wrap_angle(theta: float) -> float:
    """The same heading as theta, from -pi to pi radians, as the official schemas require (4.0 becomes 4.0 - 2 pi)."""
    return math.remainder(theta, math.tau)


@dataclass(frozen=True)
class Pose:
    """A place on the map: metres for x and y, radians for theta."""

    x: float
    y: float
    theta: float = 0.0


def build_order(
    counter: HeaderCounter,
    config: BridgeConfig,
    order_id: str,
    order_update_id: int,
    stations: Sequence[Pose],
    clock: datetime | None = None,
) -> dict[str, Any]:
    """An order that visits the stations in turn: node, edge, node, edge ... with sequenceId 0, 1, 2 ..."""
    if not stations:
        raise ValueError("an order needs at least one station")
    if order_update_id < 0:
        raise ValueError("orderUpdateId cannot be negative")
    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []
    for index, pose in enumerate(stations):
        if not all(math.isfinite(value) for value in (pose.x, pose.y, pose.theta)):
            raise ValueError("station x, y and theta must be finite numbers")
        nodes.append(
            {
                "nodeId": f"station-{index + 1}",
                "sequenceId": 2 * index,
                "released": True,
                "nodePosition": {"x": pose.x, "y": pose.y, "theta": wrap_angle(pose.theta), "mapId": MAP_ID},
                "actions": [],
            }
        )
        if index + 1 < len(stations):
            edges.append({"edgeId": f"edge-{index + 1}", "sequenceId": 2 * index + 1, "released": True, "actions": []})
    message = base_header(counter, config, clock)
    message.update({"orderId": order_id, "orderUpdateId": order_update_id, "nodes": nodes, "edges": edges})
    return message


@dataclass(frozen=True)
class NodeGoal:
    """One node of an incoming order. has_position is False when the order gave no nodePosition."""

    node_id: str
    sequence_id: int
    released: bool
    x: float = 0.0
    y: float = 0.0
    theta: float = 0.0
    has_position: bool = False
    actions: tuple[tuple[str, str], ...] = ()  # (actionId, actionType) pairs, empty when the node has none


@dataclass(frozen=True)
class EdgeGoal:
    edge_id: str
    sequence_id: int
    released: bool
    actions: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True)
class ParsedOrder:
    order_id: str
    order_update_id: int
    nodes: tuple[NodeGoal, ...]
    edges: tuple[EdgeGoal, ...]


@dataclass(frozen=True)
class InstantAction:
    action_id: str
    action_type: str
    blocking_type: str


def _require_keys(data: Any, keys: Iterable[str], where: str) -> None:
    if not isinstance(data, dict):
        raise ValueError(f"{where} must be a JSON object")
    missing = [key for key in keys if key not in data]
    if missing:
        raise ValueError(f"{where} is missing mandatory field(s): {', '.join(missing)}")


def _check_version(data: dict[str, Any]) -> None:
    if data["version"] != VDA_VERSION:
        raise ValueError(f"version must be {VDA_VERSION!r}, got {data['version']!r}")


def _parse_actions(raw_actions: Any) -> tuple[tuple[str, str], ...]:
    if not isinstance(raw_actions, list):
        raise ValueError("actions must be a list")
    pairs = []
    for raw in raw_actions:
        _require_keys(raw, ("actionId", "actionType", "blockingType"), "action")
        pairs.append((str(raw["actionId"]), str(raw["actionType"])))
    return tuple(pairs)


def _parse_node(raw: Any) -> NodeGoal:
    _require_keys(raw, ("nodeId", "sequenceId", "released", "actions"), "node")
    actions = _parse_actions(raw["actions"])
    position = raw.get("nodePosition")
    if position is None:
        return NodeGoal(raw["nodeId"], int(raw["sequenceId"]), bool(raw["released"]), actions=actions)
    _require_keys(position, ("x", "y", "mapId"), "nodePosition")
    x, y = float(position["x"]), float(position["y"])
    theta = float(position.get("theta", 0.0))
    if not all(math.isfinite(value) for value in (x, y, theta)):
        raise ValueError("nodePosition values must be finite numbers")
    if abs(theta) > THETA_LIMIT:
        raise ValueError(f"nodePosition theta must be from -pi to pi radians (VDA 5050 3.0.0), got {theta}")
    return NodeGoal(
        node_id=raw["nodeId"],
        sequence_id=int(raw["sequenceId"]),
        released=bool(raw["released"]),
        x=x,
        y=y,
        theta=theta,
        has_position=True,
        actions=actions,
    )


def parse_order(data: Any) -> ParsedOrder:
    """Check an incoming order message and return its parts. Raises ValueError with the field that is wrong."""
    _require_keys(data, ORDER_REQUIRED, "order")
    _check_version(data)
    nodes = tuple(_parse_node(raw) for raw in data["nodes"])
    edges = []
    for raw in data["edges"]:
        _require_keys(raw, ("edgeId", "sequenceId", "released", "actions"), "edge")
        edges.append(
            EdgeGoal(raw["edgeId"], int(raw["sequenceId"]), bool(raw["released"]), _parse_actions(raw["actions"]))
        )
    return ParsedOrder(
        order_id=str(data["orderId"]),
        order_update_id=int(data["orderUpdateId"]),
        nodes=nodes,
        edges=tuple(edges),
    )


def parse_instant_actions(data: Any) -> list[InstantAction]:
    """Check an instantActions message and return its actions."""
    _require_keys(data, INSTANT_ACTIONS_REQUIRED, "instantActions")
    _check_version(data)
    actions = []
    for raw in data["actions"]:
        _require_keys(raw, ACTION_REQUIRED, "action")
        if raw["blockingType"] != INSTANT_BLOCKING_TYPE:
            raise ValueError(f"an instant action's blockingType must be {INSTANT_BLOCKING_TYPE!r}, got {raw['blockingType']!r}")
        actions.append(InstantAction(str(raw["actionId"]), str(raw["actionType"]), str(raw["blockingType"])))
    return actions


def make_error(error_type: str, level: str, description: str) -> dict[str, Any]:
    """One entry of the state message's errors list."""
    if level not in ERROR_LEVELS:
        raise ValueError(f"errorLevel must be one of {ERROR_LEVELS}, got {level!r}")
    return {"errorType": error_type, "errorLevel": level, "errorDescription": description}


@dataclass
class RobotStatus:
    """Everything the state message is built from. The bridge owns one and changes it under a lock."""

    order_id: str = ""
    order_update_id: int = 0
    last_node_id: str = ""
    last_node_sequence_id: int = 0
    node_states: list[dict[str, Any]] = field(default_factory=list)
    edge_states: list[dict[str, Any]] = field(default_factory=list)
    action_states: list[dict[str, Any]] = field(default_factory=list)
    instant_action_states: list[dict[str, Any]] = field(default_factory=list)
    errors: list[dict[str, Any]] = field(default_factory=list)
    driving: bool = False
    position: Pose | None = None  # None until a pose has been received
    localized: bool = False
    state_of_charge: float = 0.0  # percent, 0 to 100
    charging: bool = False
    paused: bool = False  # True between a startPause and the next stopPause (VDA 5050 state field `paused`)


def build_state(counter: HeaderCounter, config: BridgeConfig, status: RobotStatus, clock: datetime | None = None) -> dict[str, Any]:
    """The state message: 18 mandatory fields, the optional `paused`, and mobileRobotPosition when a pose is known."""
    if not 0.0 <= status.state_of_charge <= 100.0:
        raise ValueError("state_of_charge must be between 0 and 100 percent")
    message = base_header(counter, config, clock)
    message.update(
        {
            "orderId": status.order_id,
            "orderUpdateId": status.order_update_id,
            "lastNodeId": status.last_node_id,
            "lastNodeSequenceId": status.last_node_sequence_id,
            "nodeStates": list(status.node_states),
            "edgeStates": list(status.edge_states),
            "driving": status.driving,
            "actionStates": list(status.action_states),
            "instantActionStates": list(status.instant_action_states),
            "powerSupply": {"stateOfCharge": status.state_of_charge, "charging": status.charging},
            "operatingMode": "AUTOMATIC",
            "paused": status.paused,
            "errors": list(status.errors),
            "safetyState": {"activeEmergencyStop": "NONE", "fieldViolation": False},
        }
    )
    if status.position is not None:
        message["mobileRobotPosition"] = {
            "x": status.position.x,
            "y": status.position.y,
            "theta": status.position.theta,
            "mapId": MAP_ID,
            "localized": status.localized,
        }
    return message
