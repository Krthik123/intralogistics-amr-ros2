"""Checks on the docking server set-up that need no simulator and start no ROS node.

1. docking.yaml parses and carries the keys Nav2 says are required (dock_plugins plus docks), with
   charger_1's type among the loaded plugins and a 3-number map-frame pose.
2. The dock pose sits where the charger really is: the robot's front just clears the charging_dock
   collision box of the world, and its staging pose is in open floor on the SAVED map.
3. nav.launch.py's node list and merged parameters (nav_layout.py) start the docking server and let
   lifecycle_manager_navigation activate it when use_docking is true, and leave both out when false.
4. The mission's dock request reaches this server: mission.py calls nav2_simple_commander's
   dockRobotByID, whose client uses the action name 'dock_robot', the name the Jazzy docking server
   serves (opennav_docking/src/docking_server.cpp line 76); the node has no namespace, so both resolve
   to /dock_robot. Every mission file's dock_id is listed under docks.
5. Inside the POC2 image only (skipped elsewhere): nav.launch.py builds its launch description and its
   launch_setup returns a docking_server Node. Building Node objects starts nothing.

Plain Python (PyYAML) for 1-4. Run from the repo root:
    python3 -m pytest projects/poc2-intralogistics-amr/ros2_ws/src/amr_tests/test_docking.py -q
"""

from __future__ import annotations

import importlib.util
import math
import os
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
import yaml

HERE = Path(__file__).resolve().parent
SRC = HERE.parent
BRINGUP = SRC / "amr_bringup"
CONFIG = BRINGUP / "config"
LAUNCH = BRINGUP / "launch"
MAP_YAML = BRINGUP / "maps" / "plant.yaml"
MISSION_CONFIGS = sorted((SRC / "amr_mission" / "config").glob("mission*.yaml"))
MISSION_PY = SRC / "amr_mission" / "amr_mission" / "mission.py"
sys.path.insert(0, str(LAUNCH))

import nav_layout  # noqa: E402
import zone_geometry  # noqa: E402

MAP_FROM_WORLD = (0.0, 0.0)  # map = world: maps/plant.yaml was made with known poses, the robot spawns at the origin
ROBOT_RADIUS = 0.57  # nav2_params.yaml robot_radius
CHARGER = "chg_1"  # docking.yaml charger_1 sits in front of this model of worlds/plant.sdf
# Nav2 docs, Docking Server: "dock_plugins and either docks or dock_database are required."
REQUIRED_KEYS = {"base_frame", "fixed_frame", "dock_plugins", "docks"}


def load(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def docking() -> dict:
    return load(CONFIG / "docking.yaml")["docking_server"]["ros__parameters"]


@pytest.fixture(scope="module")
def dock_pose(docking) -> tuple[float, float, float]:
    x, y, yaw = (float(v) for v in docking["charger_1"]["pose"])
    return x, y, yaw


def staging_pose(docking: dict, pose: tuple[float, float, float]) -> tuple[float, float]:
    """Staging point: staging_x_offset metres along the dock's own x axis (negative = in front)."""
    offset = float(docking["simple_charging_dock"]["staging_x_offset"])
    x, y, yaw = pose
    return x + offset * math.cos(yaw), y + offset * math.sin(yaw)


# ---- a minimal reader for the saved map (map_server trinary mode, negate 0) -------------------------

def read_saved_map() -> dict:
    meta = load(MAP_YAML)
    assert meta["mode"] == "trinary" and int(meta["negate"]) == 0
    data = (MAP_YAML.parent / meta["image"]).read_bytes()
    header = data.split(maxsplit=4)  # P5, width, height, maxval, pixels (map_saver writes no comment)
    assert header[0] == b"P5" and header[3] == b"255"
    width, height = int(header[1]), int(header[2])
    pixels = data[len(data) - width * height:]
    return {"meta": meta, "width": width, "height": height, "pixels": pixels}


def cell_state(saved: dict, col: int, row: int) -> str:
    if not (0 <= col < saved["width"] and 0 <= row < saved["height"]):
        return "unknown"
    value = saved["pixels"][(saved["height"] - 1 - row) * saved["width"] + col]
    occupancy = (255 - value) / 255.0
    if occupancy > float(saved["meta"]["occupied_thresh"]):
        return "occupied"
    if occupancy < float(saved["meta"]["free_thresh"]):
        return "free"
    return "unknown"


def occupied_within(saved: dict, x: float, y: float, radius: float) -> list[tuple[float, float]]:
    """Centres of occupied cells within radius metres of map point x, y."""
    res = float(saved["meta"]["resolution"])
    ox, oy = float(saved["meta"]["origin"][0]), float(saved["meta"]["origin"][1])
    col0, row0 = math.floor((x - ox) / res), math.floor((y - oy) / res)
    reach = math.ceil(radius / res) + 1
    found = []
    for col in range(col0 - reach, col0 + reach + 1):
        for row in range(row0 - reach, row0 + reach + 1):
            cx, cy = ox + (col + 0.5) * res, oy + (row + 0.5) * res
            if math.hypot(cx - x, cy - y) <= radius and cell_state(saved, col, row) == "occupied":
                found.append((cx, cy))
    return found


def state_at(saved: dict, x: float, y: float) -> str:
    res = float(saved["meta"]["resolution"])
    ox, oy = float(saved["meta"]["origin"][0]), float(saved["meta"]["origin"][1])
    return cell_state(saved, math.floor((x - ox) / res), math.floor((y - oy) / res))


def charger_box(world: Path) -> tuple[float, float, float, float]:
    """(x, y, size_x, size_y) of the charger's collision box, in the world frame."""
    root = ET.parse(world).getroot()
    for model in root.iter("model"):
        if model.get("name") == CHARGER:
            x, y = (float(v) for v in model.find("pose").text.split()[:2])
            size = model.find(".//collision/geometry/box/size").text.split()
            return x, y, float(size[0]), float(size[1])
    raise AssertionError(f"no {CHARGER} model in {world}")


def robot_front_m() -> float:
    """Distance from base_link to the front of the robot body box: the same function the safety zones use."""
    return zone_geometry.robot_front_m()


# ---- 1. the parameter file ---------------------------------------------------------------------------

def test_docking_file_has_the_required_keys(docking):
    assert REQUIRED_KEYS <= set(docking), REQUIRED_KEYS - set(docking)
    assert "dock_database" not in docking, "use docks or dock_database, not both"
    assert docking["fixed_frame"] == "odom"  # docs: a smooth odometry frame, not map


def test_charger_type_is_a_loaded_plugin_with_a_map_pose(docking):
    assert docking["docks"] == ["charger_1"]
    charger = docking["charger_1"]
    assert charger["type"] in docking["dock_plugins"]
    assert docking[charger["type"]]["plugin"] == "opennav_docking::SimpleChargingDock"
    assert charger["frame"] == "map"
    assert len(charger["pose"]) == 3 and all(isinstance(v, (int, float)) for v in charger["pose"])


def test_dock_trusts_its_database_pose(docking):
    """No dock detector runs in the sim, so the external detection pose must stay off."""
    plugin = docking["simple_charging_dock"]
    assert plugin["use_external_detection_pose"] is False
    assert plugin["use_battery_status"] is False  # the sim publishes no battery state


# ---- 2. the pose against the world and the saved map ------------------------------------------------

@pytest.mark.parametrize("world", ["plant.sdf", "plant_static.sdf"])
def test_robot_front_just_clears_the_charger_box(dock_pose, world):
    cx, cy, _sx, sy = charger_box(BRINGUP / "worlds" / world)
    x, y, yaw = dock_pose
    assert math.isclose(yaw, math.pi / 2, abs_tol=1e-3), "robot faces north, onto the charger's south face"
    south_face_map_y = cy - sy / 2 + MAP_FROM_WORLD[1]
    front_y = y + robot_front_m()  # facing north, the front is towards larger y
    gap = south_face_map_y - front_y
    assert 0.0 < gap <= 0.10, f"gap between robot front and charger is {gap:.3f} m"
    assert math.isclose(x, cx + MAP_FROM_WORLD[0], abs_tol=0.01), "dock on the charger's centre line"


def test_docked_footprint_holds_no_occupied_cell(dock_pose):
    """The 0.5 m charger shows on the map just ahead of the docked robot. No occupied cell may lie inside the robot's
    body box (models/amr/model.sdf) at the dock pose, or the robot would be docked inside an obstacle."""
    saved = read_saved_map()
    x, y, yaw = dock_pose
    assert state_at(saved, x, y) == "free"
    half_long, half_wide = zone_geometry.robot_front_m(), zone_geometry.robot_half_width_m()
    for cx, cy in occupied_within(saved, x, y, math.hypot(half_long, half_wide)):
        along = (cx - x) * math.cos(yaw) + (cy - y) * math.sin(yaw)
        across = -(cx - x) * math.sin(yaw) + (cy - y) * math.cos(yaw)
        assert not (abs(along) <= half_long and abs(across) <= half_wide), f"occupied cell ({cx:.2f}, {cy:.2f}) under the robot"


def test_staging_pose_is_in_open_floor(docking, dock_pose):
    saved = read_saved_map()
    sx, sy = staging_pose(docking, dock_pose)
    assert math.isclose(sx, -13.5, abs_tol=1e-6) and math.isclose(sy, 5.45, abs_tol=1e-6)
    assert state_at(saved, sx, sy) in {"free", "unknown"}  # SLAM speckle: single unknown cells
    assert occupied_within(saved, sx, sy, ROBOT_RADIUS + 0.3) == []


# ---- 3. the launch layout ----------------------------------------------------------------------------

def merged(use_docking: bool) -> dict:
    zones = {"PolygonSlow": {"points": "[]"}, "PolygonStop": {"points": "[]"}}
    return nav_layout.merge_parameters(
        load(CONFIG / "nav2_params.yaml"),
        load(CONFIG / "collision_monitor.yaml"),
        zones,
        "/maps",
        load(CONFIG / "docking.yaml") if use_docking else None,
    )


def test_docking_server_is_started_before_the_lifecycle_managers():
    names = [spec.name for spec in nav_layout.node_specs(True)]
    assert names.count("docking_server") == 1
    assert names.index("docking_server") < names.index("lifecycle_manager_navigation")
    spec = nav_layout.DOCKING_NODE
    assert (spec.package, spec.executable, spec.remap) == ("opennav_docking", "opennav_docking", ())


def test_docking_server_is_left_out_when_turned_off():
    assert "docking_server" not in [spec.name for spec in nav_layout.node_specs(False)]
    params = merged(False)
    assert "docking_server" not in params
    assert "docking_server" not in params["lifecycle_manager_navigation"]["ros__parameters"]["node_names"]


def test_merged_parameters_activate_the_docking_server():
    params = merged(True)
    assert params["docking_server"] == load(CONFIG / "docking.yaml")["docking_server"]
    names = params["lifecycle_manager_navigation"]["ros__parameters"]["node_names"]
    assert names[-1] == "docking_server" and names.count("docking_server") == 1


def test_merge_leaves_the_input_files_unchanged():
    nav = load(CONFIG / "nav2_params.yaml")
    before = list(nav["lifecycle_manager_navigation"]["ros__parameters"]["node_names"])
    nav_layout.merge_parameters(nav, load(CONFIG / "collision_monitor.yaml"),
                                {"PolygonSlow": {}, "PolygonStop": {}}, "/maps",
                                load(CONFIG / "docking.yaml"))
    assert nav["lifecycle_manager_navigation"]["ros__parameters"]["node_names"] == before
    assert "docking_server" not in before  # nav2_params.yaml itself never lists it


@pytest.mark.parametrize("use_docking", [True, False])
def test_a_params_file_that_already_lists_the_server_is_cleaned(use_docking):
    """A custom params_file saved from a docking launch: off must drop it, on must list it once."""
    nav = load(CONFIG / "nav2_params.yaml")
    nav["lifecycle_manager_navigation"]["ros__parameters"]["node_names"].insert(0, "docking_server")
    nav["docking_server"] = {"ros__parameters": {"stale": True}}
    params = nav_layout.merge_parameters(nav, load(CONFIG / "collision_monitor.yaml"),
                                         {"PolygonSlow": {}, "PolygonStop": {}}, "/maps",
                                         load(CONFIG / "docking.yaml") if use_docking else None)
    names = params["lifecycle_manager_navigation"]["ros__parameters"]["node_names"]
    assert names.count("docking_server") == (1 if use_docking else 0)
    assert ("docking_server" in params) == use_docking
    if use_docking:
        assert names[-1] == "docking_server" and "stale" not in params["docking_server"]["ros__parameters"]


def test_merge_refuses_a_docking_file_without_its_block():
    with pytest.raises(ValueError, match="docking_server"):
        nav_layout.merge_parameters(load(CONFIG / "nav2_params.yaml"), load(CONFIG / "collision_monitor.yaml"),
                                    {"PolygonSlow": {}, "PolygonStop": {}}, "/maps", {"wrong": {}})


# ---- 4. the mission talks to this server -------------------------------------------------------------

def test_mission_dock_ids_are_listed_docks(docking):
    assert MISSION_CONFIGS, "no mission*.yaml found"
    for path in MISSION_CONFIGS:
        assert load(path)["dock_id"] in docking["docks"], path.name


def test_mission_docks_through_dock_robot_by_id():
    source = MISSION_PY.read_text(encoding="utf-8")
    assert "self.navigator.dockRobotByID(self.config.dock_id)" in source


def test_simple_commander_action_name_matches_the_server():
    """Read the installed nav2_simple_commander (POC2 image); skipped where ROS is not installed."""
    spec = importlib.util.find_spec("nav2_simple_commander")
    if spec is None or not spec.submodule_search_locations:
        pytest.skip("nav2_simple_commander not installed (runs inside the POC2 image)")
    navigator = Path(next(iter(spec.submodule_search_locations))) / "robot_navigator.py"
    source = navigator.read_text(encoding="utf-8")
    # Server side: docking_server.cpp (Jazzy) line 76 creates the action server "dock_robot".
    assert "ActionClient(self, DockRobot, 'dock_robot')" in source


# ---- 5. the launch file itself (POC2 image only) -----------------------------------------------------

def test_launch_file_builds_and_starts_the_docking_server(monkeypatch):
    pytest.importorskip("launch_ros", reason="launch_ros not installed (runs inside the POC2 image)")
    from launch import LaunchContext, LaunchDescription
    from launch_ros.actions import Node

    if not os.environ.get("POC_DECISIONS"):
        pytest.skip("POC_DECISIONS not set: decisions.yaml is outside the mounted workspace")
    spec = importlib.util.spec_from_file_location("amr_nav_launch", LAUNCH / "nav.launch.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "get_package_share_directory", lambda _pkg: str(BRINGUP))

    description = module.generate_launch_description()
    assert isinstance(description, LaunchDescription)

    for use_docking, expected in (("true", 13), ("false", 12)):
        context = LaunchContext()
        context.launch_configurations.update({
            "use_sim_time": "true",
            "use_docking": use_docking,
            "params_file": str(CONFIG / "nav2_params.yaml"),
            "collision_params_file": str(CONFIG / "collision_monitor.yaml"),
            "docking_params_file": str(CONFIG / "docking.yaml"),
        })
        nodes = module.launch_setup(context)
        assert len(nodes) == expected and all(isinstance(n, Node) for n in nodes)
        packages = [n.node_package for n in nodes]
        assert ("opennav_docking" in packages) == (use_docking == "true")


@pytest.mark.parametrize("text, expected", [("true", True), (" True ", True), ("1", True), ("false", False), ("0", False)])
def test_launch_switches_read_true_and_false(text, expected):
    assert nav_layout.parse_bool("use_docking", text) is expected


@pytest.mark.parametrize("text", ["ture", "", "2"])
def test_a_misspelt_launch_switch_stops_the_launch(text):
    # Night review 2026-11-29: use_docking:=ture used to start Nav2 without the docking server, silently.
    with pytest.raises(ValueError, match="must be true or false"):
        nav_layout.parse_bool("use_docking", text)


def test_only_the_docking_server_bypasses_the_collision_monitor():
    # Every node that moves the robot publishes cmd_vel_nav (smoother -> Collision Monitor -> cmd_vel), as in
    # Nav2 Jazzy's navigation_launch.py, except the docking server (learn/DECISION-docking-safety.md).
    remaps = {spec.name: dict(spec.remap) for spec in nav_layout.node_specs(use_docking=True)}
    assert remaps["controller_server"] == {"cmd_vel": "cmd_vel_nav"}
    assert remaps["behavior_server"] == {"cmd_vel": "cmd_vel_nav"}  # was missing before the night review
    assert remaps["docking_server"] == {}
