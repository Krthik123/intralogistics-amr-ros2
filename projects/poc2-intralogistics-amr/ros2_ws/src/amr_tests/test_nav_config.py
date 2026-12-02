"""Checks on the navigation files that need no simulator: they run in the cloud sandbox and on the PC.

Covers: the YAML files load; each top-level key Nav2 needs is present; the Smac 2D planner and
MPPI controller are named; the Collision Monitor zones match decisions.yaml; the masks are
readable and have the size their YAML says.

Run from the repository root:
    python3 -m pytest projects/poc2-intralogistics-amr/ros2_ws/src/amr_tests/test_nav_config.py -q
Needs pytest and PyYAML.
"""

from __future__ import annotations

import ast
import math
import sys
from pathlib import Path

import pytest
import yaml

HERE = Path(__file__).resolve().parent
BRINGUP = HERE.parent / "amr_bringup"
CONFIG = BRINGUP / "config"
MAPS = BRINGUP / "maps"
LAUNCH = BRINGUP / "launch"
sys.path.insert(0, str(LAUNCH))

import zone_geometry as zg  # noqa: E402

# Top-level keys that nav2_params.yaml must carry: one per node the launch file starts,
# plus the costmap and filter sections those nodes read.
REQUIRED_NAV2_KEYS = {
    "bt_navigator",
    "planner_server",
    "controller_server",
    "behavior_server",
    "velocity_smoother",
    "local_costmap",
    "global_costmap",
    "costmap_filter_info_server",
    "speed_filter_info_server",
    "map_server_keepout",
    "map_server_speed",
    "lifecycle_manager_navigation",
    "lifecycle_manager_filters",
}


def load(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def test_nav2_params_load_with_required_keys():
    params = load(CONFIG / "nav2_params.yaml")
    assert REQUIRED_NAV2_KEYS <= set(params), REQUIRED_NAV2_KEYS - set(params)
    for key in REQUIRED_NAV2_KEYS:
        # The costmaps run as /<name>/<name>, so their block is nested once more (see the test below).
        block = params[key][key] if key in ("local_costmap", "global_costmap") else params[key]
        assert "ros__parameters" in block, key


def test_planner_is_smac_2d_and_controller_is_mppi():
    params = load(CONFIG / "nav2_params.yaml")
    planner = params["planner_server"]["ros__parameters"]
    assert planner["planner_plugins"] == ["GridBased"]
    assert planner["GridBased"]["plugin"] == "nav2_smac_planner::SmacPlanner2D"

    follow = params["controller_server"]["ros__parameters"]["FollowPath"]
    assert follow["plugin"] == "nav2_mppi_controller::MPPIController"
    assert follow["motion_model"] == "DiffDrive"
    assert follow["batch_size"] == 2000
    # The MPPI docs: model_dt should equal the control period.
    rate = params["controller_server"]["ros__parameters"]["controller_frequency"]
    assert abs(follow["model_dt"] - 1.0 / rate) < 1e-9


def test_filter_masks_are_wired_to_their_info_servers():
    params = load(CONFIG / "nav2_params.yaml")
    global_costmap = params["global_costmap"]["global_costmap"]["ros__parameters"]
    assert global_costmap["filters"] == ["keepout_filter", "speed_filter"]
    keepout_info = params["costmap_filter_info_server"]["ros__parameters"]
    speed_info = params["speed_filter_info_server"]["ros__parameters"]
    assert keepout_info["type"] == 0
    assert speed_info["type"] == 1
    assert keepout_info["filter_info_topic"] == global_costmap["keepout_filter"]["filter_info_topic"]
    assert speed_info["filter_info_topic"] == global_costmap["speed_filter"]["filter_info_topic"]
    assert keepout_info["mask_topic"] == params["map_server_keepout"]["ros__parameters"]["topic_name"]
    assert speed_info["mask_topic"] == params["map_server_speed"]["ros__parameters"]["topic_name"]
    # Live 2026-12-02: with relative names the costmap (inside /global_costmap) listened on
    # /global_costmap/costmap_filter_info while the info server published /costmap_filter_info, so the keepout and
    # speed masks never reached the planner and the robot drove under a rack. Every filter topic must be absolute.
    for topic in (keepout_info["filter_info_topic"], speed_info["filter_info_topic"], keepout_info["mask_topic"],
                  speed_info["mask_topic"], global_costmap["speed_filter"]["speed_limit_topic"]):
        assert topic.startswith("/"), topic


def test_collision_monitor_static_file_has_both_zones():
    monitor = load(CONFIG / "collision_monitor.yaml")["collision_monitor"]["ros__parameters"]
    assert set(monitor["polygons"]) == {"PolygonStop", "PolygonSlow"}
    assert monitor["PolygonStop"]["action_type"] == "stop"
    assert monitor["PolygonSlow"]["action_type"] == "slowdown"
    assert monitor["PolygonSlow"]["slowdown_ratio"] > 0
    assert monitor["PolygonStop"]["type"] == monitor["PolygonSlow"]["type"] == "velocity_polygon"
    assert monitor["scan"]["topic"] == "scan"


def test_zone_points_match_decisions_yaml():
    decisions = zg.load_decisions()
    settings = zg.safety_settings(decisions)
    zones = zg.collision_zone_parameters(decisions)
    slow_reach = max(x for x, _ in zg.zone_points(settings["slow_m"], settings["shape"]))
    stop_reach = max(x for x, _ in zg.zone_points(settings["stop_m"], settings["shape"]))
    assert slow_reach == pytest.approx(zg.ROBOT_FRONT_M + settings["slow_m"])
    assert stop_reach == pytest.approx(zg.ROBOT_FRONT_M + settings["stop_m"])
    assert stop_reach < slow_reach
    for name in ("PolygonSlow", "PolygonStop"):
        zone = zones[name]
        assert zone["velocity_polygons"] == list(zg.VELOCITY_SUB_ZONES)
        for sub in zg.VELOCITY_SUB_ZONES:
            points = ast.literal_eval(zone[sub]["points"])
            assert len(points) >= 4 and all(len(p) == 2 for p in points)
        forward = ast.literal_eval(zone["translation_forward"]["points"])
        backward = ast.literal_eval(zone["translation_backward"]["points"])
        reach = slow_reach if name == "PolygonSlow" else stop_reach
        assert max(x for x, _ in forward) == pytest.approx(reach, abs=1e-3)
        assert min(x for x, _ in backward) == pytest.approx(-reach, abs=1e-3)


def test_velocity_zones_never_trap_the_robot():
    """Block 5 deadlock (2026-12-02): a stop zone must let the robot turn on the spot and back away.

    Reversing uses the zone behind the robot, so an obstacle in front cannot block it; turning uses a small
    square, so only an obstacle inside the swept body circle (plus margin) blocks it. The last sub-zone covers
    every speed, as Nav2 requires for its fallback.
    """
    zone = zg.collision_zone_parameters(zg.load_decisions())["PolygonStop"]
    backward = ast.literal_eval(zone["translation_backward"]["points"])
    assert max(x for x, _ in backward) <= 0.0
    ring = ast.literal_eval(zone["rotation_left"]["points"])
    assert ring == ast.literal_eval(zone["rotation_right"]["points"])
    turn_reach = max(math.hypot(x, y) for x, y in ring)
    # Every edge lies outside the swept body circle (nearest edge, not farthest corner), but not far: a wall
    # 0.35 m beside the body (0.65 m from the centre of the 0.6 m wide plant v2 robot) must not block a turn from rest.
    nearest_edge = min(
        abs(ax * by - bx * ay) / math.hypot(bx - ax, by - ay)
        for (ax, ay), (bx, by) in zip(ring, ring[1:] + ring[:1])
    )
    assert zg.swept_radius_m() < nearest_edge <= turn_reach < zg.robot_half_width_m() + 0.35
    # Turning means turning: a slow straight creep (turn rate 0) must not match a rotation sub-zone, so it keeps
    # the full decided clearance of the forward zone.
    for name in ("rotation_left", "rotation_right"):
        assert not zone[name]["theta_min"] <= 0.0 <= zone[name]["theta_max"]
    assert zone["translation_backward"]["linear_max"] <= 0.0 <= zone["translation_forward"]["linear_min"]
    last = zone[zg.VELOCITY_SUB_ZONES[-1]]
    assert last["linear_min"] <= -0.35 and last["linear_max"] >= 0.5  # vx_min, vx_max in nav2_params.yaml
    assert last["theta_min"] <= -1.9 and last["theta_max"] >= 1.9  # wz_max in nav2_params.yaml


def test_decisions_file_comes_from_poc_decisions_inside_docker(tmp_path, monkeypatch):
    # docker-compose.yml sets POC_DECISIONS and mounts only ros2_ws, so the upward search
    # cannot work in the container; the variable must be honoured.
    target = tmp_path / "decisions.yaml"
    target.write_text("p2_3_slow_and_stop_zones: {}\n", encoding="utf-8")
    monkeypatch.delenv("POC_DECISIONS_FILE", raising=False)
    monkeypatch.setenv("POC_DECISIONS", str(target))
    assert zg.find_decisions_file() == target
    other = tmp_path / "other.yaml"
    monkeypatch.setenv("POC_DECISIONS_FILE", str(other))
    assert zg.find_decisions_file() == other


def test_zone_front_edge_is_the_robot_model_front():
    # One source of truth (night review 2026-11-29): zones and the dock pose both measure models/amr/model.sdf.
    assert zg.ROBOT_FRONT_M == pytest.approx(0.45)  # plant v2 body box 0.9 m long, centred on base_link
    stop_reach = max(x for x, _ in zg.zone_points(0.5, "front_rectangle"))
    assert stop_reach == pytest.approx(0.95)


def test_zone_width_is_the_robot_model_width_plus_margin():
    # Plant v2 (2026-12-02): the half width was a fixed 0.20 m; the new body is 0.60 m wide, so it now comes from
    # the model, 2 cm wider each side.
    assert zg.robot_half_width_m() == pytest.approx(0.30)
    assert zg.ROBOT_HALF_WIDTH_M == pytest.approx(0.32)


def test_a_model_without_a_body_box_is_refused(tmp_path):
    model = tmp_path / "model.sdf"
    model.write_text('<sdf><model name="m"><link name="base_link"/></model></sdf>', encoding="utf-8")
    with pytest.raises(ValueError, match="collision box"):
        zg.robot_front_m(model)


def test_wrong_zone_order_is_refused():
    decisions = zg.load_decisions()
    decisions["p2_3_slow_and_stop_zones"] = dict(
        decisions["p2_3_slow_and_stop_zones"], slow_distance_m=0.4, stop_distance_m=0.5
    )
    with pytest.raises(ValueError):
        zg.safety_settings(decisions)


def test_wedge_shape_widens_with_distance():
    rect = zg.zone_points(1.5, "front_rectangle")
    wedge = zg.zone_points(1.5, "front_wedge")
    assert max(y for _, y in wedge) > max(y for _, y in rect)
    with pytest.raises(ValueError):
        zg.zone_points(1.5, "circle")


def _pgm_header(path: Path) -> tuple[str, int, int, int]:
    data = path.read_bytes()
    parts = data.split(b"\n", 3)
    magic = parts[0].decode("ascii")
    width, height = (int(v) for v in parts[1].split())
    max_value = int(parts[2])
    return magic, width, height, max_value


@pytest.mark.parametrize("name", ["keepout_mask", "speed_mask"])
def test_masks_have_matching_pgm_and_yaml(name):
    meta = load(MAPS / f"{name}.yaml")
    magic, width, height, max_value = _pgm_header(MAPS / meta["image"])
    assert magic == "P5"
    plant = load(MAPS / "plant.yaml")  # the masks must cover the map exactly, or they do not line up with it
    assert meta["resolution"] == plant["resolution"] and meta["origin"] == plant["origin"]
    assert (width, height) == _pgm_header(MAPS / plant["image"])[1:3]
    assert max_value == 255
    assert (MAPS / meta["image"]).stat().st_size == len(f"P5\n{width} {height}\n255\n") + width * height


def test_speed_mask_values_are_percent_and_free_space_is_full_speed():
    meta = load(MAPS / "speed_mask.yaml")
    assert meta["mode"] == "raw"
    data = (MAPS / meta["image"]).read_bytes()
    body = data[data.index(b"255\n") + 4 :]
    values = set(body)
    decisions = zg.load_decisions()
    limit = int(zg.safety_settings(decisions)["speed_percent"])
    assert values <= {100, limit}
    assert limit in values and 100 in values


def test_costmap_sections_are_nested_like_the_node_names():
    """The costmap nodes are /local_costmap/local_costmap and /global_costmap/global_costmap, so their
    parameters sit two levels deep. One level (2026-12-02) was silently ignored: Nav2 ran its defaults
    (map frame, robot_radius 0.1, no keepout or speed filters) and no test noticed."""
    params = load(CONFIG / "nav2_params.yaml")
    for name, frame in (("local_costmap", "odom"), ("global_costmap", "map")):
        assert set(params[name]) == {name}, f"{name} must hold only a nested {name} block"
        inner = params[name][name]["ros__parameters"]
        assert inner["global_frame"] == frame
        assert inner["robot_radius"] > 0.1  # 0.1 is Nav2's default: seeing it means our value was ignored
        # A costmap layer takes its sources as one string; a list fails at start-up (found live 2026-12-02).
        assert isinstance(inner["obstacle_layer"]["observation_sources"], str)
