"""Tests for the floor file reader and graph builder (card P10-C1).

Run from the repo root:
    python3 -m pytest projects/p10-amr-quote/tests/test_floor.py -q
"""

from __future__ import annotations

import copy
import json
import math
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent
sys.path.insert(0, str(PROJECT / "src"))

from p10.floor import FloorError, build_floor, load_floor  # noqa: E402
from p10_types import NodeKind  # noqa: E402

EXAMPLE = PROJECT / "examples" / "floor_small.json"


def _raw() -> dict:
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))


def _write(tmp_path: Path, raw: dict) -> Path:
    path = tmp_path / "floor.json"
    path.write_text(json.dumps(raw), encoding="utf-8")
    return path


def test_good_floor_loads_with_expected_counts():
    graph, site = load_floor(EXAMPLE)
    assert graph.name == "demo-hall-40x25"
    assert (graph.width_m, graph.height_m) == (40.0, 25.0)
    # 9 aisle nodes (8 aisle ends and 1 crossing), 2 pick, 2 dock, 2 charger
    assert len(graph.nodes) == 15
    assert len(graph.nodes_of(NodeKind.PICK)) == 2
    assert len(graph.nodes_of(NodeKind.DOCK)) == 2
    assert len(graph.nodes_of(NodeKind.CHARGER)) == 2
    # 16 straight pieces of aisle, each two-way, plus 2 chargers off the aisle, each two-way
    assert len(graph.edges) == 36
    assert len(graph.obstacles) == 4
    assert site.orders_per_hour == 120
    assert site.shift_hours_per_day == 8
    assert site.shifts_per_day == 2
    assert site.working_days_per_year == 300


def test_every_edge_has_its_reverse_with_the_same_length():
    graph, _ = load_floor(EXAMPLE)
    pairs = {(e.from_id, e.to_id): e.length_m for e in graph.edges}
    for (a, b), length in pairs.items():
        assert (b, a) in pairs, f"no way back from {b} to {a}"
        assert math.isclose(pairs[(b, a)], length)


def test_graph_is_one_connected_piece():
    graph, _ = load_floor(EXAMPLE)
    neighbours: dict[str, set[str]] = {}
    for edge in graph.edges:
        neighbours.setdefault(edge.from_id, set()).add(edge.to_id)
    start = graph.nodes[0].id
    reached, frontier = {start}, [start]
    while frontier:
        current = frontier.pop()
        for other in neighbours.get(current, ()):
            if other not in reached:
                reached.add(other)
                frontier.append(other)
    assert reached == {node.id for node in graph.nodes}


def test_station_on_aisle_is_joined_along_the_aisle():
    graph, _ = load_floor(EXAMPLE)
    p1 = graph.node("P1")
    assert (p1.x_m, p1.y_m) == (10, 2)
    # P1 sits on A1 between (2,2) and (20,2): its neighbours are the aisle nodes at 2 m and 20 m along it
    neighbours = {e.to_id for e in graph.edges if e.from_id == "P1"}
    assert neighbours == {"aisle_2_2", "aisle_20_2"}


def test_station_off_aisle_is_joined_to_nearest_aisle_node():
    graph, _ = load_floor(EXAMPLE)
    charger = graph.node("C1")
    out_edges = [e for e in graph.edges if e.from_id == "C1"]
    assert len(out_edges) == 1
    nearest = out_edges[0].to_id
    assert nearest == "aisle_2_2"
    assert math.isclose(out_edges[0].length_m, math.hypot(charger.x_m - 2, charger.y_m - 2))


def test_missing_key_is_named(tmp_path):
    raw = _raw()
    del raw["docks"]
    with pytest.raises(FloorError, match="docks"):
        load_floor(_write(tmp_path, raw))


def test_missing_key_inside_aisle_is_named(tmp_path):
    raw = _raw()
    del raw["aisles"][0]["to"]
    with pytest.raises(FloorError, match="'to'"):
        load_floor(_write(tmp_path, raw))


def test_station_outside_floor_is_refused_and_named(tmp_path):
    raw = _raw()
    raw["pick_stations"][0]["at"] = [41, 3]
    with pytest.raises(FloorError, match="station 'P1'.*outside the floor"):
        load_floor(_write(tmp_path, raw))


def test_aisle_of_zero_length_is_refused_and_named(tmp_path):
    raw = _raw()
    raw["aisles"].append({"id": "A9", "from": [5, 5], "to": [5, 5]})
    with pytest.raises(FloorError, match="aisle 'A9' has length zero"):
        load_floor(_write(tmp_path, raw))


def test_duplicate_station_id_is_refused():
    raw = _raw()
    raw["docks"][0]["id"] = "P1"
    with pytest.raises(FloorError, match="'P1' is used more than once"):
        build_floor(raw)


def test_station_id_with_a_space_is_refused():
    raw = _raw()
    raw["pick_stations"][0]["id"] = "P 1"
    with pytest.raises(FloorError, match="id must start with a letter"):
        build_floor(raw)


def test_shelf_outside_floor_is_refused():
    raw = _raw()
    raw["shelves"][0]["size_m"] = [60, 6]
    with pytest.raises(FloorError, match="shelves"):
        build_floor(raw)


def test_no_docks_is_refused():
    raw = _raw()
    raw["docks"] = []
    with pytest.raises(FloorError, match="docks must list at least one dock"):
        build_floor(raw)


def test_bad_json_names_the_file(tmp_path):
    path = tmp_path / "broken.json"
    path.write_text("{ not json", encoding="utf-8")
    with pytest.raises(FloorError, match="broken.json is not valid JSON"):
        load_floor(path)


def test_shelf_box_centre_is_the_middle_of_the_corner_and_size():
    graph, _ = load_floor(EXAMPLE)
    first = graph.obstacles[0]
    # shelf at [4, 4] size [14, 6]: centre (11, 7)
    assert (first.x_m, first.y_m, first.w_m, first.h_m) == (11.0, 7.0, 14.0, 6.0)


def test_aisle_crossing_is_a_shared_node():
    graph, _ = load_floor(EXAMPLE)
    crossing = graph.node("aisle_20_12.5")
    assert (crossing.x_m, crossing.y_m) == (20, 12.5)
    # Along A2 the crossing joins (2,12.5) and station P2 (30,12.5); along A6 it joins (20,2) and (20,23).
    neighbours = {e.to_id for e in graph.edges if e.from_id == crossing.id}
    assert neighbours == {"aisle_2_12.5", "P2", "aisle_20_2", "aisle_20_23"}
