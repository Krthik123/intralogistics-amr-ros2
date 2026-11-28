"""Write a FloorGraph as one Gazebo SDF world (XML text, SDF version 1.9).

The world is for the PC check only: Gazebo draws the floor the buyer described. The simulator never reads it.
Standard library only. No ROS, no Gazebo import.
"""

from __future__ import annotations

import math
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

_CONTRACTS = Path(__file__).resolve().parents[2] / "contracts"
if str(_CONTRACTS) not in sys.path:
    sys.path.insert(0, str(_CONTRACTS))

from p10_types import FloorGraph, Node, NodeKind  # noqa: E402

SDF_VERSION = "1.9"
AISLE_WIDTH_M = 1.2  # drawing width of an aisle, coder default
AISLE_THICKNESS_M = 0.01  # drawing thickness of an aisle, so it sits just above the floor
SHELF_HEIGHT_M = 1.5  # drawing height of a shelf box, coder default (not racking)
STATION_RADIUS_M = 0.4  # drawing radius of a station marker, coder default
STATION_HEIGHT_M = 0.3  # drawing height of a station marker, coder default
STATION_MODEL_PREFIX = {NodeKind.PICK: "pick", NodeKind.DOCK: "dock", NodeKind.CHARGER: "charger"}
MIN_DRAWN_LENGTH_M = 1e-6  # zero-length links are not drawn (SDF boxes need a size above zero)


def graph_to_sdf(graph: FloorGraph) -> str:
    """Return one SDF 1.9 document: floor plane, one box per shelf, aisle boxes and one marker per station."""
    root = ET.Element("sdf", version=SDF_VERSION)
    world = ET.SubElement(root, "world", name=_sdf_name(graph.name, "floor"))
    _floor_model(world, graph)
    if graph.obstacles:
        _shelves_model(world, graph)
    _aisles_model(world, graph)
    for node in graph.nodes:
        if node.kind in STATION_MODEL_PREFIX:
            _station_model(world, node)
    ET.indent(root, space="  ")
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root, encoding="unicode") + "\n"


def _sdf_name(text: str, fallback: str) -> str:
    """SDF names here use letters, digits and underscores only."""
    cleaned = re.sub(r"[^A-Za-z0-9_]", "_", text).strip("_")
    return cleaned or fallback


def _pose(x: float, y: float, z: float, yaw: float = 0.0) -> str:
    return f"{x:.4f} {y:.4f} {z:.4f} 0 0 {yaw:.6f}"


def _static_model(world: ET.Element, name: str, pose: str) -> ET.Element:
    model = ET.SubElement(world, "model", name=name)
    ET.SubElement(model, "static").text = "true"
    ET.SubElement(model, "pose").text = pose
    return model


def _box_link(model: ET.Element, name: str, pose: str, size: tuple[float, float, float], collide: bool) -> None:
    link = ET.SubElement(model, "link", name=name)
    ET.SubElement(link, "pose").text = pose
    for kind in ("collision", "visual"):
        if kind == "collision" and not collide:
            continue
        part = ET.SubElement(link, kind, name=f"{name}_{kind}")
        geometry = ET.SubElement(part, "geometry")
        box = ET.SubElement(geometry, "box")
        ET.SubElement(box, "size").text = " ".join(f"{value:.4f}" for value in size)


def _floor_model(world: ET.Element, graph: FloorGraph) -> None:
    """One plane that covers the whole floor, centred on the middle of the floor size."""
    model = _static_model(world, "floor", _pose(graph.width_m / 2, graph.height_m / 2, 0.0))
    link = ET.SubElement(model, "link", name="ground")
    for kind in ("collision", "visual"):
        part = ET.SubElement(link, kind, name=f"ground_{kind}")
        geometry = ET.SubElement(part, "geometry")
        plane = ET.SubElement(geometry, "plane")
        ET.SubElement(plane, "normal").text = "0 0 1"
        ET.SubElement(plane, "size").text = f"{graph.width_m:.4f} {graph.height_m:.4f}"


def _shelves_model(world: ET.Element, graph: FloorGraph) -> None:
    """One box per obstacle. The Box centre is taken from the floor file as is."""
    model = _static_model(world, "shelves", _pose(0.0, 0.0, 0.0))
    for index, box in enumerate(graph.obstacles):
        _box_link(
            model,
            name=f"shelf_{index}",
            pose=_pose(box.x_m, box.y_m, SHELF_HEIGHT_M / 2),
            size=(box.w_m, box.h_m, SHELF_HEIGHT_M),
            collide=True,
        )


def _aisles_model(world: ET.Element, graph: FloorGraph) -> None:
    """Each two-way link is drawn once as a thin flat box, along its straight line."""
    nodes = {node.id: node for node in graph.nodes}
    model = _static_model(world, "aisles", _pose(0.0, 0.0, 0.0))
    drawn: set[tuple[str, str]] = set()
    index = 0
    for edge in graph.edges:
        pair = tuple(sorted((edge.from_id, edge.to_id)))
        if pair in drawn or edge.length_m < MIN_DRAWN_LENGTH_M:
            continue
        drawn.add(pair)
        start, end = nodes[edge.from_id], nodes[edge.to_id]
        mid_x = (start.x_m + end.x_m) / 2
        mid_y = (start.y_m + end.y_m) / 2
        yaw = math.atan2(end.y_m - start.y_m, end.x_m - start.x_m)
        _box_link(
            model,
            name=f"aisle_{index}",
            pose=_pose(mid_x, mid_y, AISLE_THICKNESS_M / 2, yaw),
            size=(edge.length_m, AISLE_WIDTH_M, AISLE_THICKNESS_M),
            collide=False,
        )
        index += 1


def _station_model(world: ET.Element, node: Node) -> None:
    """A cylinder marker for one pick station, dock or charger, named <kind>_<id> (for example pick_P1)."""
    name = _sdf_name(f"{STATION_MODEL_PREFIX[node.kind]}_{node.id}", "station")
    model = _static_model(world, name, _pose(node.x_m, node.y_m, 0.0))
    link = ET.SubElement(model, "link", name="body")
    ET.SubElement(link, "pose").text = _pose(0.0, 0.0, STATION_HEIGHT_M / 2)
    part = ET.SubElement(link, "visual", name=f"{name}_marker")
    geometry = ET.SubElement(part, "geometry")
    cylinder = ET.SubElement(geometry, "cylinder")
    ET.SubElement(cylinder, "radius").text = f"{STATION_RADIUS_M:.4f}"
    ET.SubElement(cylinder, "length").text = f"{STATION_HEIGHT_M:.4f}"
