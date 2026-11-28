# Algorithm card: examples/floor_small.json

## 1. Purpose

The demo floor: a 40 m by 25 m hall with six aisles (a grid of two long and four cross lines), two pick stations on the aisles, two docks, two chargers off the aisles and four shelf blocks. It is the input to the sample run and to the PC check. The layout is invented for the demo; it is not a real site and carries no buyer's figures.

## 2. Inputs and outputs

- Input: this JSON file, in the format of `contracts/p10_types.py:FLOOR_FILE_FORMAT`.
- Output: when read by `src/p10/floor.py:load_floor`, a graph of 15 nodes (9 aisle, 6 station) and 36 one-way edges, 4 shelf boxes, and a site profile of 120 orders an hour, 8 hours a shift, 2 shifts a day, 300 working days a year.

## 3. Algorithm

1. The file is read as JSON and checked key by key, one value at a time, by the reader; this file holds only data and no steps: `src/p10/floor.py:build_floor`
2. The six aisles are given as straight from-to pairs; the reader turns the crossings and ends into shared nodes: `src/p10/floor.py:_build_graph`
3. Pick station P1 (10, 2) sits on aisle A1, so it is joined to the aisle nodes on either side of it: `src/p10/floor.py:_project`
4. Chargers C1 and C2 sit off the aisles, so each is joined to the nearest aisle corner: `src/p10/floor.py:_build_graph`
5. The shelf blocks are read as corner-plus-size boxes and turned into centre-plus-size: `src/p10/floor.py:_shelves`

## 4. Parameters and decisions

- Size 40 by 25 m, orders 120 an hour, shifts 2 of 8 hours, 300 working days: taken from the demo brief in `projects/p10-amr-quote/SPEC.md` section 3. The demo's own values, not a site's.
- The layout (aisle positions, station and shelf positions) is a coder choice to make a grid with crossings and a T-junction, so every rule in the reader is exercised. Not a measured hall.
- The station ids (P1, P2, D1, D2, C1, C2) and shelf sizes are demo labels.

## 5. What breaks

- An aisle end moved off the grid so it crosses no other aisle: the graph splits in two. The test `tests/test_floor.py:test_graph_is_one_connected_piece` catches it.
- A station moved 0.1 m off its aisle: it becomes a spur to the nearest corner, and the robot drives out and back. The test on P1's neighbours catches a change in the on-aisle rule.
- A shelf moved across an aisle line: accepted by the reader, drawn through the aisle in Gazebo.
- Changing the orders figure here does not change the layout; it changes only the demand the simulator reads.

## 6. Diagram

```mermaid
flowchart LR
    J[floor_small.json] --> R[floor reader]
    R --> G[15 nodes, 36 edges, 4 shelves]
    R --> S[site: 120 orders an hour]
```
