"""Read a floor file and build the FloorGraph the fleet simulator uses.

The floor file format is FLOOR_FILE_FORMAT in contracts/p10_types.py. Units: metres and hours.
Standard library only. No ROS, no Gazebo.
"""

from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path
from typing import Any

_CONTRACTS = Path(__file__).resolve().parents[2] / "contracts"
if str(_CONTRACTS) not in sys.path:
    sys.path.insert(0, str(_CONTRACTS))

from p10_types import Box, Edge, FloorGraph, Node, NodeKind, SiteProfile  # noqa: E402

ON_AISLE_TOL_M = 0.05  # a station this close to an aisle line sits on that aisle
POINT_DECIMALS = 2  # aisle points that round to the same 2 decimals (0.01 m) are one node
ID_PATTERN = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")
REQUIRED_KEYS = (
    "name",
    "size_m",
    "aisles",
    "pick_stations",
    "docks",
    "orders_per_hour",
    "shift_hours_per_day",
    "shifts_per_day",
    "working_days_per_year",
)


class FloorError(ValueError):
    """The floor file is wrong. The message names the key or the id to fix."""


def load_floor(path: str | Path) -> tuple[FloorGraph, SiteProfile]:
    """Read the JSON file and build the graph. Refuses with a FloorError that names the problem."""
    path = Path(path)
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise FloorError(f"{path.name} is not valid JSON ({error.msg}, line {error.lineno})") from error
    return build_floor(raw)


def build_floor(raw: Any) -> tuple[FloorGraph, SiteProfile]:
    """Check an already-parsed floor (a dict) and build the graph and the site profile."""
    if not isinstance(raw, dict):
        raise FloorError("floor file must be a JSON object")
    for key in REQUIRED_KEYS:
        if key not in raw:
            raise FloorError(f"floor file is missing key '{key}'")

    name = _text("name", raw["name"])
    width, height = _size(raw["size_m"])
    shift_hours = _number("shift_hours_per_day", raw["shift_hours_per_day"], minimum=0.0, maximum=24.0)
    if shift_hours == 0.0:
        raise FloorError("shift_hours_per_day must be more than 0")
    site = SiteProfile(
        orders_per_hour=_number("orders_per_hour", raw["orders_per_hour"], minimum=0.0),
        shift_hours_per_day=shift_hours,
        shifts_per_day=_integer("shifts_per_day", raw["shifts_per_day"], minimum=1),
        working_days_per_year=_integer("working_days_per_year", raw["working_days_per_year"], minimum=1),
    )

    aisles = _aisles(raw["aisles"], width, height)
    if not aisles:
        raise FloorError("aisles must list at least one aisle")

    seen_ids: set[str] = set()
    stations: list[tuple[str, float, float, NodeKind]] = []
    stations += _stations("pick_stations", raw["pick_stations"], NodeKind.PICK, width, height, seen_ids)
    stations += _stations("docks", raw["docks"], NodeKind.DOCK, width, height, seen_ids)
    stations += _stations("chargers", raw.get("chargers", []), NodeKind.CHARGER, width, height, seen_ids)
    if not any(kind is NodeKind.PICK for *_, kind in stations):
        raise FloorError("pick_stations must list at least one station")
    if not any(kind is NodeKind.DOCK for *_, kind in stations):
        raise FloorError("docks must list at least one dock")

    shelves = _shelves(raw.get("shelves", []), width, height)
    graph = _build_graph(name, width, height, aisles, stations, shelves)
    return graph, site


# ---- checking the file, one value at a time -------------------------------------------------


def _text(key: str, value: Any) -> str:
    if not isinstance(value, str) or not value.strip():
        raise FloorError(f"'{key}' must be a non-empty text")
    return value.strip()


def _number(key: str, value: Any, minimum: float, maximum: float | None = None) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise FloorError(f"'{key}' must be a number, got {value!r}")
    number = float(value)
    if number < minimum or (maximum is not None and number > maximum):
        bound = f"from {minimum:g} to {maximum:g}" if maximum is not None else f"{minimum:g} or more"
        raise FloorError(f"'{key}' must be {bound}, got {value!r}")
    return number


def _integer(key: str, value: Any, minimum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise FloorError(f"'{key}' must be a whole number, got {value!r}")
    if value < minimum:
        raise FloorError(f"'{key}' must be {minimum} or more, got {value!r}")
    return value


def _list(key: str, value: Any) -> list[Any]:
    if not isinstance(value, list):
        raise FloorError(f"'{key}' must be a list")
    return value


def _point(where: str, value: Any) -> tuple[float, float]:
    if not isinstance(value, list) or len(value) != 2:
        raise FloorError(f"{where} must be [x, y] in metres, got {value!r}")
    x, y = value
    for coordinate in (x, y):
        if isinstance(coordinate, bool) or not isinstance(coordinate, (int, float)):
            raise FloorError(f"{where} must be [x, y] with numbers, got {value!r}")
    return float(x), float(y)


def _size(value: Any) -> tuple[float, float]:
    width, height = _point("'size_m'", value)
    if width <= 0 or height <= 0:
        raise FloorError(f"'size_m' must be two numbers above 0, got {value!r}")
    return width, height


def _inside(x: float, y: float, width: float, height: float) -> bool:
    return 0.0 <= x <= width and 0.0 <= y <= height


def _id(where: str, value: Any, seen: set[str]) -> str:
    if not isinstance(value, str) or not ID_PATTERN.match(value):
        raise FloorError(f"{where} id must start with a letter and use only letters, digits and _, got {value!r}")
    if value in seen:
        raise FloorError(f"id '{value}' is used more than once")
    seen.add(value)
    return value


def _aisles(value: Any, width: float, height: float) -> list[tuple[str, tuple[float, float], tuple[float, float]]]:
    aisles = []
    seen: set[str] = set()
    for index, item in enumerate(_list("aisles", value)):
        where = f"aisle {index + 1} in 'aisles'"
        if not isinstance(item, dict):
            raise FloorError(f"{where} must be an object with id, from and to")
        for key in ("id", "from", "to"):
            if key not in item:
                raise FloorError(f"{where} is missing key '{key}'")
        aisle_id = _id("aisle", item["id"], seen)
        start = _point(f"aisle '{aisle_id}' 'from'", item["from"])
        end = _point(f"aisle '{aisle_id}' 'to'", item["to"])
        for x, y in (start, end):
            if not _inside(x, y, width, height):
                raise FloorError(f"aisle '{aisle_id}' end at ({x:g}, {y:g}) is outside the floor {width:g} x {height:g} m (key aisles)")
        if math.hypot(end[0] - start[0], end[1] - start[1]) < 1e-9:
            raise FloorError(f"aisle '{aisle_id}' has length zero (from and to are the same point)")
        aisles.append((aisle_id, start, end))
    return aisles


def _stations(
    key: str, value: Any, kind: NodeKind, width: float, height: float, seen: set[str]
) -> list[tuple[str, float, float, NodeKind]]:
    stations = []
    for index, item in enumerate(_list(key, value)):
        where = f"item {index + 1} in '{key}'"
        if not isinstance(item, dict):
            raise FloorError(f"{where} must be an object with id and at")
        for field_name in ("id", "at"):
            if field_name not in item:
                raise FloorError(f"{where} is missing key '{field_name}'")
        station_id = _id(f"'{key}'", item["id"], seen)
        x, y = _point(f"station '{station_id}' 'at' (key {key})", item["at"])
        if not _inside(x, y, width, height):
            raise FloorError(
                f"station '{station_id}' at ({x:g}, {y:g}) is outside the floor {width:g} x {height:g} m (key {key})"
            )
        stations.append((station_id, x, y, kind))
    return stations


def _shelves(value: Any, width: float, height: float) -> list[Box]:
    boxes = []
    for index, item in enumerate(_list("shelves", value)):
        where = f"shelf {index + 1} in 'shelves'"
        if not isinstance(item, dict):
            raise FloorError(f"{where} must be an object with at and size_m")
        for field_name in ("at", "size_m"):
            if field_name not in item:
                raise FloorError(f"{where} is missing key '{field_name}'")
        corner_x, corner_y = _point(f"{where} 'at' (south-west corner)", item["at"])
        size_w, size_h = _point(f"{where} 'size_m'", item["size_m"])
        if size_w <= 0 or size_h <= 0:
            raise FloorError(f"{where} 'size_m' must be above 0, got {item['size_m']!r}")
        if not (_inside(corner_x, corner_y, width, height) and _inside(corner_x + size_w, corner_y + size_h, width, height)):
            raise FloorError(f"{where} is outside the floor {width:g} x {height:g} m (key shelves)")
        boxes.append(Box(x_m=corner_x + size_w / 2, y_m=corner_y + size_h / 2, w_m=size_w, h_m=size_h))
    return boxes


# ---- building the graph -----------------------------------------------------------------------

Segment = tuple[tuple[float, float], tuple[float, float]]


def _intersection(seg_a: Segment, seg_b: Segment) -> tuple[float, float] | None:
    """Where two aisle lines cross, when both lines reach the crossing. Parallel lines give None."""
    (x1, y1), (x2, y2) = seg_a
    (x3, y3), (x4, y4) = seg_b
    denominator = (x2 - x1) * (y4 - y3) - (y2 - y1) * (x4 - x3)
    if abs(denominator) < 1e-12:
        return None
    t = ((x3 - x1) * (y4 - y3) - (y3 - y1) * (x4 - x3)) / denominator
    u = ((x3 - x1) * (y2 - y1) - (y3 - y1) * (x2 - x1)) / denominator
    tolerance = 1e-9
    if -tolerance <= t <= 1 + tolerance and -tolerance <= u <= 1 + tolerance:
        return x1 + t * (x2 - x1), y1 + t * (y2 - y1)
    return None


def _project(segment: Segment, x: float, y: float) -> tuple[float, float]:
    """Return (where along the line, 0 at the start and 1 at the end, unclamped) and (distance to the segment, m)."""
    (x1, y1), (x2, y2) = segment
    dx, dy = x2 - x1, y2 - y1
    along = ((x - x1) * dx + (y - y1) * dy) / (dx * dx + dy * dy)
    clamped = min(1.0, max(0.0, along))
    nearest_x, nearest_y = x1 + clamped * dx, y1 + clamped * dy
    return along, math.hypot(x - nearest_x, y - nearest_y)


def _build_graph(
    name: str,
    width: float,
    height: float,
    aisles: list[tuple[str, tuple[float, float], tuple[float, float]]],
    stations: list[tuple[str, float, float, NodeKind]],
    shelves: list[Box],
) -> FloorGraph:
    segments = [(aisle_id, (start, end)) for aisle_id, start, end in aisles]

    # Step 1: every aisle end and every crossing of two aisles is one aisle node. Equal points share a node.
    aisle_nodes: list[Node] = []
    node_at: dict[tuple[float, float], Node] = {}

    def aisle_node(x: float, y: float) -> Node:
        key = (round(x, POINT_DECIMALS), round(y, POINT_DECIMALS))
        if key not in node_at:
            node = Node(id=f"aisle_{key[0]:g}_{key[1]:g}", kind=NodeKind.AISLE, x_m=key[0], y_m=key[1])
            node_at[key] = node
            aisle_nodes.append(node)
        return node_at[key]

    for _, (start, end) in segments:
        aisle_node(*start)
        aisle_node(*end)
    for index, (_, seg_a) in enumerate(segments):
        for _, seg_b in segments[index + 1 :]:
            crossing = _intersection(seg_a, seg_b)
            if crossing is not None:
                aisle_node(*crossing)

    # Step 2: stations become nodes. A station id may not reuse a generated aisle node id.
    aisle_ids = {node.id for node in aisle_nodes}
    station_nodes: list[tuple[Node, float, float]] = []
    for station_id, x, y, kind in stations:
        if station_id in aisle_ids:
            raise FloorError(f"station id '{station_id}' clashes with a generated aisle node id; rename it")
        station_nodes.append((Node(id=station_id, kind=kind, x_m=x, y_m=y), x, y))

    edges: list[Edge] = []

    def two_way(a: Node, b: Node) -> None:
        length = math.hypot(b.x_m - a.x_m, b.y_m - a.y_m)
        edges.append(Edge(from_id=a.id, to_id=b.id, length_m=length))
        edges.append(Edge(from_id=b.id, to_id=a.id, length_m=length))

    # Step 3: along each aisle, put every aisle node and every station that lies on it in order of
    # distance from the aisle start, and join neighbours in both directions.
    station_on_any_aisle = {node.id: False for node, _, _ in station_nodes}
    for _, seg in segments:
        chain: list[tuple[float, Node]] = []
        for node in aisle_nodes:
            along, distance = _project(seg, node.x_m, node.y_m)
            if distance <= ON_AISLE_TOL_M:
                chain.append((along, node))
        for node, x, y in station_nodes:
            along, distance = _project(seg, x, y)
            if distance <= ON_AISLE_TOL_M:
                chain.append((along, node))
                station_on_any_aisle[node.id] = True
        chain.sort(key=lambda item: (item[0], item[1].id))
        for (_, previous), (_, following) in zip(chain, chain[1:]):
            two_way(previous, following)

    # Step 4: a station off every aisle is joined to the nearest aisle node (straight line, both ways).
    for node, x, y in station_nodes:
        if station_on_any_aisle[node.id]:
            continue
        nearest = min(aisle_nodes, key=lambda candidate: (math.hypot(candidate.x_m - x, candidate.y_m - y), candidate.id))
        two_way(node, nearest)

    return FloorGraph(
        name=name,
        width_m=width,
        height_m=height,
        nodes=aisle_nodes + [node for node, _, _ in station_nodes],
        edges=edges,
        obstacles=shelves,
    )
