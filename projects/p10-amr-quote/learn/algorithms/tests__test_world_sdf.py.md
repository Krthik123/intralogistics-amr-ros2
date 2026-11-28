# Algorithm card: tests/test_world_sdf.py

## 1. Purpose

Proves the Gazebo world writer produces an XML file with the shape the PC check expects: parses as XML, declares SDF 1.9, has one model per station, one plane matching the floor, one box per shelf, one aisle box per two-way link, sanitised names, and no ROS or Gazebo import. Gazebo's own parser is the real check, and it runs on the PC (see `PC_CHECKS.md`).

## 2. Inputs and outputs

- Input: `examples/floor_small.json`, and a small inline floor for the name test.
- Output: pass or fail per test. Run with `python3 -m pytest projects/p10-amr-quote/tests/test_world_sdf.py -q`.

## 3. Algorithm

1. Write the demo world and parse it back as XML; check the root is `sdf` with `version` 1.9. `tests/test_world_sdf.py:test_output_parses_as_xml_and_declares_sdf_1_9`
2. Count the station models by their name prefix and compare with the station count (six). `tests/test_world_sdf.py:test_one_model_per_station`
3. Check the floor plane's normal and size match the floor. `tests/test_world_sdf.py:test_floor_plane_matches_floor_size`
4. Check there is one shelf link with a box for each shelf (four). `tests/test_world_sdf.py:test_one_box_per_shelf`
5. Check each undirected link is drawn once in the aisle model (18 links). `tests/test_world_sdf.py:test_each_two_way_link_is_drawn_once`
6. Scan the floor and writer source for ROS or Gazebo imports. `tests/test_world_sdf.py:test_writer_has_no_ros_or_gazebo_import`
7. Check a world name with a slash, an ampersand and spaces comes out as underscores. `tests/test_world_sdf.py:test_world_name_is_sanitised`

## 4. Parameters and decisions

- The expected counts (six stations, four shelves, 18 aisle links) follow from the demo layout and are checked against the layout by hand. Coder choice.
- The banned import list is a coder choice: it covers the names a ROS or Gazebo import would use.

## 5. What breaks

- A test that only checks the text starts with `<sdf`: it would pass a broken file. The parse, the plane and the model counts check the structure.
- The XML parse here is a self-check on text the writer built, not a read of an outside file, so it does not need a hardened parser.

## 6. Diagram

```mermaid
flowchart LR
    W[written SDF text] --> P[parse as XML]
    P --> C{version, models, plane, shelves, links ok?}
    C -->|yes| G[pass]
    C -->|no| F[names the failing check]
```
