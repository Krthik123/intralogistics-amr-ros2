"""Checks for the plant stations (plant v2) that need no simulator.

1. Every station in config/factory_stations.yaml sits in free space on the SAVED map (maps/plant.yaml +
   plant.pgm), with no occupied or unknown cell within the robot radius plus one cell.
2. No station puts the robot's body inside a keepout rectangle (maps/make_filter_masks.py), and each station's
   front stops 0.5-0.65 m from the object it faces, outside the 0.5 m stop zone.
3. Map frame = world frame: the robot spawns at the world origin in the plant worlds.
4. mission_factory.yaml's pick_up and drop_off are exact copies of the named stations.
Plain Python (PyYAML only). Run from the repo root:
    python3 -m pytest projects/poc2-intralogistics-amr/tests/test_factory_stations.py -q
"""

from __future__ import annotations

import math
from pathlib import Path

import pytest
import yaml

POC2 = Path(__file__).resolve().parents[1]
BRINGUP = POC2 / "ros2_ws" / "src" / "amr_bringup"
STATIONS_FILE = BRINGUP / "config" / "factory_stations.yaml"
MAP_YAML = BRINGUP / "maps" / "plant.yaml"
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


def keepouts() -> list[tuple[float, float, float, float]]:
    import sys

    sys.path.insert(0, str(BRINGUP / "maps"))
    import make_filter_masks

    return make_filter_masks.KEEPOUT_RECTANGLES


def body_points(st: dict, half_long: float = 0.45, half_wide: float = 0.30, step: float = 0.05):
    """Points on the outline of the robot's 0.90 x 0.60 m body box at a station, in the map frame."""
    c, s = math.cos(st["yaw"]), math.sin(st["yaw"])
    n_long, n_wide = round(2 * half_long / step), round(2 * half_wide / step)
    local = [(-half_long + i * step, sy) for i in range(n_long + 1) for sy in (-half_wide, half_wide)]
    local += [(sx, -half_wide + j * step) for j in range(n_wide + 1) for sx in (-half_long, half_long)]
    return [(st["x"] + a * c - b * s, st["y"] + a * s + b * c) for a, b in local]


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
    """Guard against a checker that passes everything: map (0, 6.2) is inside machine cnc_2."""
    col, row = saved_map.cell(0.0, 6.2)
    inside = saved_map.state(col, row) != "free" or saved_map.blocked_cells_within(0.0, 6.2, 0.25)
    assert inside, "the free-space check would accept a station inside a machine"


# ---- 2. outside the keepouts, front at the right distance ----------------------------------------------

def test_no_station_puts_the_body_in_a_keepout(config):
    for name, st in config["stations"].items():
        for x0, y0, x1, y1 in keepouts():
            inside = [p for p in body_points(st) if x0 <= p[0] <= x1 and y0 <= p[1] <= y1]
            assert not inside, f"{name}: body enters keepout ({x0}, {y0}, {x1}, {y1}) at {inside[0]}"


def test_each_station_front_stops_outside_the_stop_zone(config, saved_map):
    """March from the front bumper along the heading; the first keepout or occupied cell is 0.5-0.65 m away."""
    rects = keepouts()
    for name, st in config["stations"].items():
        c, s = math.cos(st["yaw"]), math.sin(st["yaw"])
        gap = None
        for i in range(1, 41):  # up to 2 m ahead, in 5 cm steps
            d = i * 0.05
            px, py = st["x"] + (0.45 + d) * c, st["y"] + (0.45 + d) * s
            if saved_map.state(*saved_map.cell(px, py)) == "occupied" or any(
                    x0 <= px <= x1 and y0 <= py <= y1 for x0, y0, x1, y1 in rects):
                gap = d
                break
        assert gap is not None and 0.5 <= gap <= 0.65, f"{name}: object ahead at {gap} m"


# ---- 3. map frame = world frame ---------------------------------------------------------------------------

def test_map_offset_matches_the_spawn_point(config):
    """The plant map was built with known poses in the world frame, and the robot spawns at the world origin."""
    assert config["map_from_world_offset"] == [0.0, 0.0]
    launch = (BRINGUP / "launch" / "sim.launch.py").read_text(encoding="utf-8")
    assert """"-x", "0.0",""" in launch and """"'0.0' if ", is_plant""" in launch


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
    assert loaded.stations["pick_up"].x == pytest.approx(-12.75)
