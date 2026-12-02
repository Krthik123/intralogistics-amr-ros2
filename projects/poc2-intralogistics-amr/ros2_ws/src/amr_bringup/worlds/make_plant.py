"""Write worlds/plant.sdf (with people and a forklift) and worlds/plant_static.sdf (without them, for SLAM mapping).

The hall is the Fuel "Depot" (models/fuel, fetched by tools/fetch_fuel_models.sh) without its crates. Its walls
are visual only, so invisible collision boxes are added at the measured inner faces and pillars.
Every pose is world frame, metres and radians. The robot spawns at the origin facing +x, so map frame = world frame.
Layout and reasons: learn/DESIGN-plant-v2.md. Run from anywhere:  python3 worlds/make_plant.py
"""

from __future__ import annotations

import math
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
FUEL = HERE.parent / "models" / "fuel"

# Measured from Depot.dae x 0.6 (scratch script, 2026-12-02): inner wall faces and the free-standing pillars.
HALL_X = (-14.79, 14.71)
HALL_Y = (-7.38, 7.11)
PILLARS = [(-7.54, -3.88), (-7.54, 3.62), (7.46, -3.88), (7.46, 3.62)]  # 0.46 m square, floor to roof
STAIRS = ((12.37, 13.66), (2.54, 3.46))  # x range, y range

MACHINES = {  # name: (x, y, size x, size y, height, rgb)
    "cnc_1": (-4.0, 6.2, 2.0, 1.6, 2.0, "0.55 0.62 0.70"),
    "cnc_2": (0.0, 6.2, 2.0, 1.6, 2.0, "0.55 0.62 0.70"),
    "press": (4.0, 6.2, 2.0, 1.6, 2.6, "0.75 0.22 0.18"),
}
CHARGERS = {"chg_1": (-13.5, 6.85), "chg_2": (-11.5, 6.85)}  # 0.6 x 0.4 x 0.5 m boxes against the north wall
CONVEYOR_Y = -1.5
CONVEYOR_X = [-2.0 + 0.5 * i for i in range(12)]  # 0.5 m blocks, x -2.25 .. 3.75
RACK_ROWS_Y = [-1.0, -5.0]  # each row: two 2.5 x 1.3 m racks, x -14.0 .. -9.0
RACK_X = [-12.75, -10.25]
LINES_Y = [-1.5, -5.0]  # each line: three 2.1 x 0.84 m tables, long side along x, x 7.95 .. 14.25
TABLE_X = [9.0, 11.1, 13.2]
PALLETS = [(11.3, -6.6), (12.6, -6.6)]
PALLET_JACK = (9.9, -6.6, 1.5708)
HAND_CARTS = [(10.6, 5.6, 0.0), (11.9, 5.6, 0.0)]

FORKLIFT_X = 5.0
FORKLIFT_Y = (-5.8, 0.0)  # its origin travels between these; forks point +y and reach 2.3 m ahead
WORKERS = {  # name: (start, end, speed m/s); they walk back and forth
    "worker_1": ((-6.0, -6.5), (-6.0, 4.0), 1.0),  # crosses the rack aisle and the main aisle
    "worker_2": ((-6.0, 2.8), (6.0, 2.8), 0.8),  # walks along the machine row
}


def box(name, x, y, z, sx, sy, sz, rgb=None, collide=True):
    """A static box model. rgb None = collision only (invisible)."""
    col = f"<collision name='c'><geometry><box><size>{sx} {sy} {sz}</size></box></geometry></collision>" if collide else ""
    vis = ""
    if rgb:
        vis = (f"<visual name='v'><geometry><box><size>{sx} {sy} {sz}</size></box></geometry>"
               f"<material><ambient>{rgb} 1</ambient><diffuse>{rgb} 1</diffuse></material></visual>")
    return (f"<model name='{name}'><static>true</static><pose>{x} {y} {z} 0 0 0</pose>"
            f"<link name='link'>{col}{vis}</link></model>")


def include(uri, name, x, y, z=0.0, yaw=0.0):
    return f"<include><uri>model://{uri}</uri><name>{name}</name><pose>{x} {y} {z} 0 0 {yaw}</pose><static>true</static></include>"


def hall():
    """The Depot model with its crates removed and its relative paths made absolute (model://Depot/...)."""
    text = (FUEL / "Depot" / "model.sdf").read_text(encoding="utf-8")
    model = text[text.index("<model"): text.rindex("</model>") + len("</model>")]
    for part in ("BOXSET_visual", "crates"):
        model, n = re.subn(rf"<visual name=\"{part}\">.*?</visual>", "", model, flags=re.S)
        assert n == 1, part
    model = re.sub(r"<(uri|albedo_map|normal_map|metalness_map|roughness_map|emissive_map|light_map)([^>]*)>"
                   r"(meshes|materials)/", r"<\1\2>model://Depot/\3/", model)
    model = model.replace('name="Depot"', 'name="hall"').replace("ignition-gazebo-", "gz-sim-")
    return model.replace("ignition::gazebo::", "gz::sim::")


def hall_collisions():
    (x0, x1), (y0, y1) = HALL_X, HALL_Y
    t = 0.3
    out = [
        box("wall_n", 0, y1 + t / 2, 1.5, x1 - x0 + 2 * t, t, 3.0, collide=True),
        box("wall_s", 0, y0 - t / 2, 1.5, x1 - x0 + 2 * t, t, 3.0, collide=True),
        box("wall_e", x1 + t / 2, (y0 + y1) / 2, 1.5, t, y1 - y0, 3.0, collide=True),
        box("wall_w", x0 - t / 2, (y0 + y1) / 2, 1.5, t, y1 - y0, 3.0, collide=True),
    ]
    out += [box(f"pillar_{i}", x, y, 1.5, 0.46, 0.46, 3.0) for i, (x, y) in enumerate(PILLARS)]
    (sx0, sx1), (sy0, sy1) = STAIRS
    out.append(box("stairs", (sx0 + sx1) / 2, (sy0 + sy1) / 2, 1.0, sx1 - sx0, sy1 - sy0, 2.0))
    return out


def machine(name, x, y, sx, sy, h, rgb):
    """A machine: body, a control cabinet on the aisle side, a dark window and an orange beacon."""
    return (
        f"<model name='{name}'><static>true</static><pose>{x} {y} 0 0 0 0</pose><link name='link'>"
        f"<collision name='c'><pose>0 0 {h / 2} 0 0 0</pose><geometry><box><size>{sx} {sy} {h}</size></box></geometry></collision>"
        f"<visual name='body'><pose>0 0 {h / 2} 0 0 0</pose><geometry><box><size>{sx} {sy} {h}</size></box></geometry>"
        f"<material><ambient>{rgb} 1</ambient><diffuse>{rgb} 1</diffuse><specular>0.3 0.3 0.3 1</specular></material></visual>"
        f"<visual name='window'><pose>-0.3 {-sy / 2 - 0.01} {h * 0.6} 0 0 0</pose><geometry><box><size>0.9 0.02 0.6</size></box></geometry>"
        f"<material><ambient>0.08 0.1 0.14 1</ambient><diffuse>0.08 0.1 0.14 1</diffuse></material></visual>"
        f"<visual name='cabinet'><pose>{sx / 2 - 0.25} {-sy / 2 - 0.15} 0.9 0 0 0</pose><geometry><box><size>0.4 0.3 1.8</size></box></geometry>"
        f"<material><ambient>0.85 0.85 0.8 1</ambient><diffuse>0.85 0.85 0.8 1</diffuse></material></visual>"
        f"<visual name='beacon'><pose>{sx / 2 - 0.2} {sy / 2 - 0.2} {h + 0.15} 0 0 0</pose><geometry><cylinder><radius>0.06</radius><length>0.3</length></cylinder></geometry>"
        f"<material><ambient>1 0.5 0 1</ambient><diffuse>1 0.5 0 1</diffuse><emissive>0.6 0.3 0 1</emissive></material></visual>"
        f"</link></model>"
    )


def charger(name, x, y):
    return (
        f"<model name='{name}'><static>true</static><pose>{x} {y} 0.25 0 0 0</pose><link name='link'>"
        f"<collision name='c'><geometry><box><size>0.6 0.4 0.5</size></box></geometry></collision>"
        f"<visual name='body'><geometry><box><size>0.6 0.4 0.5</size></box></geometry>"
        f"<material><ambient>0.15 0.15 0.17 1</ambient><diffuse>0.15 0.15 0.17 1</diffuse></material></visual>"
        f"<visual name='led'><pose>0 -0.205 0.15 0 0 0</pose><geometry><box><size>0.3 0.01 0.05</size></box></geometry>"
        f"<material><ambient>0 1 0.3 1</ambient><diffuse>0 1 0.3 1</diffuse><emissive>0 0.8 0.2 1</emissive></material></visual>"
        f"</link></model>"
    )


# Contact bitmasks: the robot's collisions are 0x01 (models/amr/model.sdf), the forklift's 0x02, so the two never touch.
# Live 2026-12-02: the AMR's Collision Monitor stopped it in the lane, the joint-driven forklift has no driver to brake,
# and it pushed the robot into the south wall. The lidars still see the forklift (they render visuals), so the robot
# still slows and stops for it; only the crushing is gone.
NO_AMR = "<surface><contact><collide_bitmask>0x02</collide_bitmask></contact></surface>"


def forklift():
    """The Fuel forklift on a straight rail: a prismatic joint driven by a position controller.

    A target position (topic /forklift/target, metres along +y) comes from sim.launch.py, which alternates the
    two ends. A position target cannot drift, unlike a timed velocity command.
    """
    lo, hi = FORKLIFT_Y
    return f"""
    <model name="forklift">
      <pose>{FORKLIFT_X} {lo} 0 0 0 0</pose>
      <link name="rail"><inertial><mass>1</mass></inertial></link>
      <joint name="anchor" type="fixed"><parent>world</parent><child>rail</child></joint>
      <link name="body">
        <inertial><mass>500</mass><inertia><ixx>300</ixx><iyy>300</iyy><izz>300</izz></inertia></inertial>
        <visual name="v"><geometry><mesh><uri>model://Forklift/base_visual.glb</uri></mesh></geometry></visual>
        <collision name="body"><pose>0 -0.05 1.1 0 0 0</pose><geometry><box><size>1.2 2.1 2.0</size></box></geometry>{NO_AMR}</collision>
        <collision name="forks"><pose>0 1.65 0.18 0 0 0</pose><geometry><box><size>0.7 1.3 0.12</size></box></geometry>{NO_AMR}</collision>
      </link>
      <joint name="drive" type="prismatic">
        <parent>rail</parent><child>body</child>
        <axis><xyz>0 1 0</xyz><limit><lower>0</lower><upper>{hi - lo}</upper><effort>1e6</effort></limit></axis>
      </joint>
      <plugin filename="gz-sim-joint-position-controller-system" name="gz::sim::systems::JointPositionController">
        <joint_name>drive</joint_name>
        <topic>/forklift/target</topic>
        <use_velocity_commands>true</use_velocity_commands>
        <p_gain>0.6</p_gain><i_gain>0</i_gain><d_gain>0</d_gain>
        <cmd_max>0.8</cmd_max><cmd_min>-0.8</cmd_min>
      </plugin>
    </model>"""


def worker(name, start, end, speed):
    """A walking person (Fuel "actor - relative paths" walk animation), back and forth, turning at each end."""
    (x0, y0), (x1, y1) = start, end
    out_yaw = math.atan2(y1 - y0, x1 - x0)
    back_yaw = math.atan2(y0 - y1, x0 - x1)
    leg = math.hypot(x1 - x0, y1 - y0) / speed
    points = [(0.0, x0, y0, out_yaw), (leg, x1, y1, out_yaw), (leg + 1.0, x1, y1, back_yaw),
              (2 * leg + 1.0, x0, y0, back_yaw), (2 * leg + 2.0, x0, y0, out_yaw)]
    waypoints = "".join(f"<waypoint><time>{t:.2f}</time><pose>{x} {y} 1.0 0 0 {yaw:.4f}</pose></waypoint>"
                        for t, x, y, yaw in points)
    walk = "model://actor_relative_paths/meshes/walk.dae"
    return (f"<actor name='{name}'><skin><filename>{walk}</filename><scale>1.0</scale></skin>"
            f"<animation name='walking'><filename>{walk}</filename><scale>1.0</scale><interpolate_x>true</interpolate_x></animation>"
            f"<script><loop>true</loop><auto_start>true</auto_start>"
            f"<trajectory id='0' type='walking'>{waypoints}</trajectory></script></actor>")


def world(name, movers):
    parts = [hall(), *hall_collisions()]
    parts += [machine(n, *m) for n, m in MACHINES.items()]
    parts += [charger(n, x, y) for n, (x, y) in CHARGERS.items()]
    parts += [include("conveyor_block", f"conveyor_{i}", x, CONVEYOR_Y) for i, x in enumerate(CONVEYOR_X)]
    for r, y in enumerate(RACK_ROWS_Y):
        for k, x in enumerate(RACK_X):
            parts.append(include("Pallet_Rack", f"rack_{r}_{k}", x, y))
            parts.append(include("Pallet_Standard", f"rack_{r}_{k}_floor_pallet", x, y))
            parts.append(include("Pallet_Standard", f"rack_{r}_{k}_shelf_pallet", x, y, 1.51))
    for line, y in enumerate(LINES_Y):
        for k, x in enumerate(TABLE_X):
            parts.append(include("Packing_Station", f"line_{line}_table_{k}", x, y, 0.0, 1.5708))
    parts += [include("Pallet_Standard", f"pallet_{i}", x, y) for i, (x, y) in enumerate(PALLETS)]
    parts.append(include("Pallet_Jack", "pallet_jack", *PALLET_JACK[:2], 0.0, PALLET_JACK[2]))
    parts += [include("Hand_Cart", f"hand_cart_{i}", x, y, 0.0, yaw) for i, (x, y, yaw) in enumerate(HAND_CARTS)]
    if movers:
        parts.append(forklift())
        parts += [worker(n, *w) for n, w in WORKERS.items()]
    body = "\n    ".join(parts)
    return f"""<?xml version="1.0"?>
<!-- GENERATED by worlds/make_plant.py: edit that file, not this one. {"With" if movers else "Without"} people and forklift. -->
<sdf version="1.9">
  <world name="{name}">
    <physics name="1ms" type="ode"><max_step_size>0.001</max_step_size><real_time_factor>1.0</real_time_factor></physics>
    <plugin filename="gz-sim-physics-system" name="gz::sim::systems::Physics"/>
    <plugin filename="gz-sim-user-commands-system" name="gz::sim::systems::UserCommands"/>
    <plugin filename="gz-sim-scene-broadcaster-system" name="gz::sim::systems::SceneBroadcaster"/>
    <plugin filename="gz-sim-sensors-system" name="gz::sim::systems::Sensors"><render_engine>ogre2</render_engine></plugin>
    <plugin filename="gz-sim-imu-system" name="gz::sim::systems::Imu"/>
    <scene><ambient>0.45 0.45 0.45 1</ambient><background>0.7 0.75 0.8 1</background><shadows>true</shadows></scene>
    <light type="directional" name="sun">
      <cast_shadows>false</cast_shadows><pose>0 0 12 0 0 0</pose>
      <diffuse>0.7 0.7 0.7 1</diffuse><specular>0.1 0.1 0.1 1</specular><direction>-0.4 0.2 -0.9</direction>
    </light>
    {body}
  </world>
</sdf>
"""


def main():
    (HERE / "plant.sdf").write_text(world("plant", movers=True), encoding="utf-8")
    (HERE / "plant_static.sdf").write_text(world("plant", movers=False), encoding="utf-8")
    print("wrote plant.sdf and plant_static.sdf")


if __name__ == "__main__":
    main()
