"""Tests for the Gazebo SDF writer (card P10-C1). Checks the XML shape. Gazebo itself is the PC check.

Run from the repo root:
    python3 -m pytest projects/p10-amr-quote/tests/test_world_sdf.py -q
"""

from __future__ import annotations

import sys
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent
sys.path.insert(0, str(PROJECT / "src"))

from p10.floor import load_floor  # noqa: E402
from p10.world_sdf import graph_to_sdf  # noqa: E402
from p10_types import NodeKind  # noqa: E402

EXAMPLE = PROJECT / "examples" / "floor_small.json"


def _sdf() -> tuple[str, ET.Element]:
    graph, _ = load_floor(EXAMPLE)
    text = graph_to_sdf(graph)
    return text, ET.fromstring(text)


def test_output_parses_as_xml_and_declares_sdf_1_9():
    text, root = _sdf()
    assert text.startswith('<?xml version="1.0" encoding="UTF-8"?>')
    assert root.tag == "sdf"
    assert root.get("version") == "1.9"
    assert root.find("world") is not None


def test_one_model_per_station():
    graph, _ = load_floor(EXAMPLE)
    _, root = _sdf()
    names = [model.get("name") for model in root.iter("model")]
    station_models = [name for name in names if name.startswith(("pick_", "dock_", "charger_"))]
    stations = [n for n in graph.nodes if n.kind in (NodeKind.PICK, NodeKind.DOCK, NodeKind.CHARGER)]
    assert len(station_models) == len(stations) == 6
    assert len(set(names)) == len(names), "model names must be unique"
    for node in stations:
        prefix = {NodeKind.PICK: "pick", NodeKind.DOCK: "dock", NodeKind.CHARGER: "charger"}[node.kind]
        assert f"{prefix}_{node.id}" in names


def test_floor_plane_matches_floor_size():
    _, root = _sdf()
    plane = root.find("./world/model[@name='floor']/link/collision/geometry/plane")
    assert plane is not None
    assert plane.find("normal").text == "0 0 1"
    assert plane.find("size").text == "40.0000 25.0000"


def test_one_box_per_shelf():
    _, root = _sdf()
    shelves = root.findall("./world/model[@name='shelves']/link")
    assert len(shelves) == 4
    for link in shelves:
        assert link.find("collision/geometry/box") is not None


def test_each_two_way_link_is_drawn_once():
    graph, _ = load_floor(EXAMPLE)
    _, root = _sdf()
    aisle_links = root.findall("./world/model[@name='aisles']/link")
    undirected = {tuple(sorted((e.from_id, e.to_id))) for e in graph.edges}
    assert len(aisle_links) == len(undirected) == 18


def test_writer_has_no_ros_or_gazebo_import():
    for name in ("floor.py", "world_sdf.py"):
        source = (PROJECT / "src" / "p10" / name).read_text(encoding="utf-8")
        for banned in ("import rclpy", "from rclpy", "import gz", "from gz", "import gazebo", "from gazebo"):
            assert banned not in source, f"{name} must not import {banned!r}"


def test_world_name_is_sanitised():
    from p10.floor import build_floor
    from p10.world_sdf import graph_to_sdf as write

    raw = {
        "name": "Hall A/1 & 2",
        "size_m": [10, 10],
        "aisles": [{"id": "A1", "from": [1, 1], "to": [9, 1]}],
        "pick_stations": [{"id": "P1", "at": [5, 1]}],
        "docks": [{"id": "D1", "at": [9, 1]}],
        "orders_per_hour": 10,
        "shift_hours_per_day": 8,
        "shifts_per_day": 1,
        "working_days_per_year": 200,
    }
    graph, _ = build_floor(raw)
    root = ET.fromstring(write(graph))
    assert root.find("world").get("name") == "Hall_A_1___2"
