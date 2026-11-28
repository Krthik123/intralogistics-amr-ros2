# Algorithm card: src/p10/world_sdf.py

## 1. Purpose

Writes the floor graph as one Gazebo SDF 1.9 world, so Gazebo (on the PC) can draw the floor the buyer described: the floor plane, the shelves, the aisles and one marker per station. It is a picture for the PC check, not an input to the sales number.

## 2. Inputs and outputs

- Input: a `FloorGraph` from `src/p10/floor.py:load_floor` (metres).
- Output: a Python `str` holding one XML document: an XML declaration, then `<sdf version="1.9">` with one `<world>`. Inside the world: model `floor`, model `shelves` (only if there are shelves), model `aisles`, and one model per station named `pick_<id>`, `dock_<id>` or `charger_<id>`.
- Drawing constants (metres): aisle width 1.2, aisle thickness 0.01, shelf height 1.5, station marker radius 0.4 and height 0.3. Coder defaults for drawing only.

## 3. Algorithm

1. Start the document: the `sdf` root with `version="1.9"`, then the `world` named after the floor with spaces and symbols replaced by underscores. `src/p10/world_sdf.py:graph_to_sdf`
2. Write the floor as one static model with a single plane, centred at half the floor width and height, normal straight up, size equal to the floor. `src/p10/world_sdf.py:_floor_model`
3. Write each obstacle as a box of its size, centred on its centre point, standing 1.5 m high. `src/p10/world_sdf.py:_shelves_model`
4. Draw each two-way link once (the pair of one-way edges is one link), as a thin flat box: centred on the midpoint, length equal to the link length, turned to the angle of the line (atan2 of the rise over the run). Skip links of zero length. `src/p10/world_sdf.py:_aisles_model`
5. Write one static model per station with a cylinder marker, so the station can be found by eye in Gazebo. `src/p10/world_sdf.py:_station_model`
6. Indent the XML and return it with the declaration in front. `src/p10/world_sdf.py:graph_to_sdf`

## 4. Parameters and decisions

- `SDF_VERSION` = "1.9", as the card asks. Not yet confirmed against Gazebo: the official SDF 1.9 spec pages could not be read in this session, so the element names are from the SDF format as known to the builder. The PC check `gz sdf -k` is the test that decides.
- `AISLE_WIDTH_M`, `AISLE_THICKNESS_M`, `SHELF_HEIGHT_M`, `STATION_RADIUS_M`, `STATION_HEIGHT_M`: drawing sizes, coder defaults, not measured on any site. They do not change any number in the quote.
- Names are letters, digits and underscores (`_sdf_name`). Coder choice so Gazebo accepts them.
- Shelves are boxes, not racking. The world carries no certification.

## 5. What breaks

- A wrong SDF element name or a missing `<pose>`: Gazebo refuses the file. The PC check `gz sdf -k` prints the line number; the fix is in this file, not in the floor.
- A zero-size box (a zero-length link): Gazebo rejects it, so links below 1e-6 m are skipped.
- A station model name that repeats another model name: Gazebo may load only one of them. Names are kept unique by the id rules in `floor.py`.
- A drawn aisle wider than the real aisle: the picture misleads the buyer about the space. The width is a drawing default, so say so on the picture.
- The world is drawn from the floor file, so a wrong station position in the file is drawn exactly where it was typed. The picture checks the file, not the site.

## 6. Diagram

```mermaid
flowchart LR
    G[FloorGraph] --> F[floor plane]
    G --> S[shelf boxes]
    G --> A[aisle boxes, once per link]
    G --> M[station markers]
    F --> X[SDF 1.9 XML text]
    S --> X
    A --> X
    M --> X
```
