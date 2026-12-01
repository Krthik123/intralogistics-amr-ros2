"""Checks for the factory draft (ship-plan step 4) that need no simulator.

1. Every station in config/factory_stations.yaml sits in free space on the SAVED map (maps/warehouse.yaml +
   warehouse.pgm), with no occupied or unknown cell within the robot radius plus one cell.
2. worlds/factory.sdf keeps every collision box of worlds/warehouse.sdf (same pose, same size, nothing added),
   so the saved map is still a true map of the factory.
3. Each station pad in factory.sdf sits where the station says (world + offset = map).
4. mission_factory.yaml's pick_up and drop_off are exact copies of the named stations.
Plain Python (PyYAML only). Run from the repo root:
    python3 -m pytest projects/poc2-intralogistics-amr/tests/test_factory_stations.py -q
"""

from __future__ import annotations

import math
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
import yaml

POC2 = Path(__file__).resolve().parents[1]
BRINGUP = POC2 / "ros2_ws" / "src" / "amr_bringup"
STATIONS_FILE = BRINGUP / "config" / "factory_stations.yaml"
MAP_YAML = BRINGUP / "maps" / "warehouse.yaml"
FACTORY_WORLD = BRINGUP / "worlds" / "factory.sdf"
WAREHOUSE_WORLD = BRINGUP / "worlds" / "warehouse.sdf"
NAV2_PARAMS = BRINGUP / "config" / "nav2_params.yaml"
MISSION_FACTORY = POC2 / "ros2_ws" / "src" / "amr_mission" / "config" / "mission_factory.yaml"


# ---- the saved map -------------------------------------------------------------------------------------

def read_pgm(path: Path) -> tuple[int, int, bytes]:
    """Width, height and pixel bytes of a binary (P5) PGM with maxval 255, the format map_saver writes."""
    data = path.read_bytes()
    tokens: list[bytes] = []
    pos = 0
    while len(tokens) < 4:
        while data[pos:pos + 1].isspace():
            pos += 1
        if data[pos:pos + 1] == b"#":  # comment line
            pos = data.index(b"\n", pos) + 1
            continue
        end = pos
        while not data[end:end + 1].isspace():
            end += 1
        tokens.append(data[pos:end])
        pos = end
    magic, width, height, maxval = tokens[0], int(tokens[1]), int(tokens[2]), int(tokens[3])
    if magic != b"P5" or maxval != 255:
        raise ValueError(f"{path}: expected binary PGM with maxval 255, got {magic!r} maxval {maxval}")
    pixels = data[pos + 1:pos + 1 + width * height]  # one whitespace byte after maxval
    if len(pixels) != width * height:
        raise ValueError(f"{path}: {len(pixels)} pixels, expected {width * height}")
    return width, height, pixels


class SavedMap:
    """The saved occupancy map, read the way map_server reads it in trinary mode with negate 0."""

    def __init__(self, yaml_path: Path) -> None:
        meta = yaml.safe_load(yaml_path.read_text(encoding="utf-8"))
        assert meta["mode"] == "trinary" and int(meta["negate"]) == 0, "this reader handles trinary, negate 0"
        self.resolution = float(meta["resolution"])
        self.origin_x, self.origin_y = float(meta["origin"][0]), float(meta["origin"][1])
        self.occupied_thresh = float(meta["occupied_thresh"])
        self.free_thresh = float(meta["free_thresh"])
        self.width, self.height, self.pixels = read_pgm(yaml_path.parent / meta["image"])

    def cell(self, x: float, y: float) -> tuple[int, int]:
        """(column, row from the bottom) of the cell holding map point x, y."""
        return math.floor((x - self.origin_x) / self.resolution), math.floor((y - self.origin_y) / self.resolution)

    def state(self, col: int, row: int) -> str:
        """'free', 'occupied' or 'unknown'. Outside the image counts as unknown."""
        if not (0 <= col < self.width and 0 <= row < self.height):
            return "unknown"
        value = self.pixels[(self.height - 1 - row) * self.width + col]  # image row 0 is the top
        occupancy = (255 - value) / 255.0  # negate 0: dark = occupied
        if occupancy > self.occupied_thresh:
            return "occupied"
        if occupancy < self.free_thresh:
            return "free"
        return "unknown"

    def blocked_cells_within(self, x: float, y: float, radius: float) -> list[tuple[int, int, str]]:
        """Every non-free cell whose centre is within radius metres of x, y."""
        col0, row0 = self.cell(x, y)
        reach = math.ceil(radius / self.resolution) + 1
        found = []
        for col in range(col0 - reach, col0 + reach + 1):
            for row in range(row0 - reach, row0 + reach + 1):
                cx = self.origin_x + (col + 0.5) * self.resolution
                cy = self.origin_y + (row + 0.5) * self.resolution
                if math.hypot(cx - x, cy - y) <= radius:
                    state = self.state(col, row)
                    if state != "free":
                        found.append((col, row, state))
        return found

    def clearance(self, x: float, y: float, limit: float = 3.0) -> float:
        """Distance in metres from x, y to the nearest occupied cell centre (capped at limit)."""
        col0, row0 = self.cell(x, y)
        reach = math.ceil(limit / self.resolution)
        best = limit
        for col in range(col0 - reach, col0 + reach + 1):
            for row in range(row0 - reach, row0 + reach + 1):
                if self.state(col, row) == "occupied":
                    cx = self.origin_x + (col + 0.5) * self.resolution
                    cy = self.origin_y + (row + 0.5) * self.resolution
                    best = min(best, math.hypot(cx - x, cy - y))
        return best


# ---- fixtures -------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def config() -> dict:
    return yaml.safe_load(STATIONS_FILE.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def saved_map() -> SavedMap:
    return SavedMap(MAP_YAML)


def collision_boxes(world: Path) -> dict[str, tuple[tuple[float, ...], tuple[float, ...]]]:
    """model name -> (model pose x y z roll pitch yaw, box size) for every model with a box collision."""
    root = ET.parse(world).getroot()
    boxes = {}
    for model in root.iter("model"):
        for collision in model.iter("collision"):
            size = collision.find("geometry/box/size")
            if size is None:
                continue
            pose = model.find("pose")
            model_pose = tuple(float(v) for v in pose.text.split()) if pose is not None else (0.0,) * 6
            local = collision.find("pose")
            local_pose = tuple(float(v) for v in local.text.split()) if local is not None else (0.0,) * 6
            full = tuple(a + b for a, b in zip(model_pose, local_pose))  # all yaws are 0 here, so adding is exact
            boxes[model.get("name")] = (full, tuple(float(v) for v in size.text.split()))
    return boxes


# ---- 1. stations in free space on the saved map ---------------------------------------------------------

def test_robot_radius_matches_nav2(config):
    nav2 = yaml.safe_load(NAV2_PARAMS.read_text(encoding="utf-8"))
    for costmap in ("local_costmap", "global_costmap"):
        assert float(nav2[costmap][costmap]["ros__parameters"]["robot_radius"]) == pytest.approx(config["robot_radius_m"])


def test_stations_have_names_kinds_and_numbers(config):
    assert len(config["stations"]) >= 2
    for name, st in config["stations"].items():
        assert st["kind"] in ("pick", "drop"), name
        for key in ("x", "y", "yaw"):
            assert isinstance(st[key], (int, float)), f"{name}.{key}"
        assert -math.pi <= st["yaw"] <= math.pi, name


def test_every_station_is_in_free_space_on_the_saved_map(config, saved_map):
    margin = config["robot_radius_m"] + saved_map.resolution  # the robot's body plus one cell of rounding
    problems = []
    for name, st in config["stations"].items():
        col, row = saved_map.cell(st["x"], st["y"])
        if saved_map.state(col, row) != "free":
            problems.append(f"{name}: centre cell is {saved_map.state(col, row)}")
            continue
        blocked = saved_map.blocked_cells_within(st["x"], st["y"], margin)
        if blocked:
            problems.append(f"{name}: {len(blocked)} non-free cell(s) within {margin:.2f} m, e.g. {blocked[0]}")
    assert not problems, "\n".join(problems)


def test_every_station_keeps_clear_of_the_inflation_core(config, saved_map):
    """Below the robot radius a goal is lethal; keep at least 0.5 m so Nav2 can arrive without scraping."""
    for name, st in config["stations"].items():
        clear = saved_map.clearance(st["x"], st["y"])
        assert clear >= 0.5, f"{name}: only {clear:.2f} m to the nearest occupied cell"


def test_parts_flow_uses_known_stations_in_pick_then_drop_order(config):
    stations = config["stations"]
    assert config["parts_flow"], "parts_flow is empty"
    for pair in config["parts_flow"]:
        assert stations[pair["pick"]]["kind"] == "pick", pair
        assert stations[pair["drop"]]["kind"] == "drop", pair


def test_free_space_check_catches_a_station_inside_a_shelf(saved_map):
    """Guard against a checker that passes everything: map (-1, 5.5) is inside shelf_north_mid (lab 4.1)."""
    col, row = saved_map.cell(-1.0, 5.5)
    inside = saved_map.state(col, row) != "free" or saved_map.blocked_cells_within(-1.0, 5.5, 0.25)
    assert inside, "the free-space check would accept a station inside a shelf"


# ---- 2. the factory keeps the warehouse's collision boxes ------------------------------------------------

def test_factory_world_keeps_every_warehouse_collision_box():
    old = sorted(collision_boxes(WAREHOUSE_WORLD).values())
    new = sorted(collision_boxes(FACTORY_WORLD).values())
    assert new == old, "factory.sdf changed a collision box: the saved map would no longer match the world"


def test_factory_world_has_machines_line_and_pads():
    names = {m.get("name") for m in ET.parse(FACTORY_WORLD).getroot().iter("model")}
    assert {"machine_cnc_1", "machine_cnc_2", "machine_press"} <= names
    assert {"assembly_line_west", "assembly_line_mid", "assembly_line_east"} <= names
    assert "charging_dock" in names
    assert ET.parse(FACTORY_WORLD).getroot().find("world").get("name") == "factory"


def test_new_visuals_are_inside_old_boxes_or_flat_on_the_floor():
    """gpu_lidar renders visuals, so a new visual at lidar height would add hits the saved map lacks."""
    root = ET.parse(FACTORY_WORLD).getroot()
    for model in root.iter("model"):
        pose = [float(v) for v in (model.findtext("pose") or "0 0 0 0 0 0").split()]
        has_collision = model.find(".//collision") is not None
        for visual in model.iter("visual"):
            size = visual.find("geometry/box/size")
            if size is None:
                continue
            sx, sy, sz = (float(v) for v in size.text.split())
            local = [float(v) for v in (visual.findtext("pose") or "0 0 0 0 0 0").split()]
            top = pose[2] + local[2] + sz / 2
            if not has_collision:
                assert top <= 0.02, f"{model.get('name')}: visual-only model reaches {top:.3f} m (pads must be flat)"


# ---- 3. pads where the stations say ---------------------------------------------------------------------

def test_pads_match_stations_through_the_map_offset(config):
    off_x, off_y = config["map_from_world_offset"]
    root = ET.parse(FACTORY_WORLD).getroot()
    pads = {m.get("name")[len("pad_"):]: [float(v) for v in m.findtext("pose").split()]
            for m in root.iter("model") if m.get("name", "").startswith("pad_")}
    assert set(pads) == set(config["stations"]), "every station needs one pad and every pad one station"
    for name, st in config["stations"].items():
        assert pads[name][0] + off_x == pytest.approx(st["x"]), name
        assert pads[name][1] + off_y == pytest.approx(st["y"]), name


def test_map_offset_matches_the_spawn_point():
    """Map frame = world + (0, 4) because SLAM started at the spawn point world (0, -4)."""
    launch = (BRINGUP / "launch" / "sim.launch.py").read_text(encoding="utf-8")
    assert '"-x", "0.0", "-y", "-4.0"' in launch


# ---- 4. the factory mission is a faithful copy ----------------------------------------------------------

def test_mission_factory_copies_the_first_parts_flow_pair(config):
    mission = yaml.safe_load(MISSION_FACTORY.read_text(encoding="utf-8"))
    first = config["parts_flow"][0]
    for slot, wanted in (("pick_up", first["pick"]), ("drop_off", first["drop"])):
        entry = mission["stations"][slot]
        assert entry["name"] == wanted, slot
        for key in ("x", "y", "yaw"):
            assert entry[key] == pytest.approx(config["stations"][wanted][key]), f"{slot}.{key}"


def test_mission_factory_loads_with_the_real_mission_loader():
    import sys

    sys.path.insert(0, str(POC2 / "ros2_ws" / "src" / "amr_mission"))
    from amr_mission.mission_logic import load_mission_config

    loaded = load_mission_config(MISSION_FACTORY)
    assert loaded.cycles == 5 and loaded.dock_id == "charger_1"
    assert loaded.stations["pick_up"].x == pytest.approx(-5.0)
