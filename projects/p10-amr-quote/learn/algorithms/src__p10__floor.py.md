# Algorithm card: src/p10/floor.py

## 1. Purpose

Turns the buyer's floor description (a JSON file of aisles, stations, docks, chargers, shelves and the order pattern) into the graph of points a robot can stop at and drive between, plus the site's busy-ness numbers. The fleet simulator and the cost model read this graph; nothing else in the product reads the floor file.

## 2. Inputs and outputs

- Input: a floor file path, or an already-parsed dict in the format of `contracts/p10_types.py:FLOOR_FILE_FORMAT`. Lengths in metres, times in hours.
- Output: `(FloorGraph, SiteProfile)`. `FloorGraph` has the floor size in metres, `Node` objects (id, kind, x and y in metres from the south-west corner), `Edge` objects (from id, to id, length in metres, one direction each), and `Box` obstacles (centre x and y, width and height in metres). `SiteProfile` has orders per hour, shift hours per day, shifts per day and working days per year.
- Error: `FloorError`, a `ValueError`. Its message names the key or the id that is wrong.

## 3. Algorithm

1. Read the JSON and check every required key is present; a missing key is named in the error. `src/p10/floor.py:build_floor`
2. Check each value: the size is two positive numbers, the rates are numbers at or above zero, the shift hours are above zero and at most 24, the counts are whole numbers. `src/p10/floor.py:_number`
3. Check each aisle: it has an id, a start and an end inside the floor, and a length above zero. `src/p10/floor.py:_aisles`
4. Check each station (pick, dock, charger): an id made of letters, digits and underscores, used once across the whole file, and a point inside the floor. `src/p10/floor.py:_stations`
5. Make one aisle node at each aisle end and at each point where two aisle lines cross. Points that agree to 0.01 m are one node, so two aisles that meet share a node. `src/p10/floor.py:_build_graph`
6. Find each crossing of two aisle lines by solving the two-line equation for the position along each line; parallel lines have no crossing. `src/p10/floor.py:_intersection`
7. Make a node for each station. A station id may not reuse an id that a generated aisle node already has. `src/p10/floor.py:_build_graph`
8. For each aisle line, collect every aisle node and every station that lies within 0.05 m of it, sort them by distance from the aisle start, and join each neighbour pair in both directions with the straight-line distance. `src/p10/floor.py:_project`
9. A station that lies on no aisle is joined in both directions to the nearest aisle node by straight line. `src/p10/floor.py:_build_graph`
10. Turn the shelf boxes from south-west corner plus size into centre plus size, and return the graph with the site profile. `src/p10/floor.py:build_floor`

## 4. Parameters and decisions

- `ON_AISLE_TOL_M` = 0.05 m. A station this close to an aisle line is on it. Coder default, a rounding allowance for numbers typed by hand.
- `POINT_DECIMALS` = 2. Each aisle point is rounded to 2 decimals (0.01 m) and points that round to the same numbers are one node. Points closer than 0.01 m can still round apart (0.004 rounds to 0.00, 0.006 to 0.01), so type a shared crossing point with the same numbers in both aisles. Coder default.
- `ID_PATTERN` (letter first, then letters, digits, underscore). Coder choice: the ids become names in the Gazebo world, so spaces and symbols are refused here.
- Shelf `at` is the south-west corner, not the centre. Coder choice; the format text does not say which. Confirm with a buyer's drawing.
- Shift hours must be above 0 and at most 24. Coder choice: a day cannot have more hours than that.
- No rupee value is read here. The floor carries no money.

## 5. What breaks

- A station typed more than 5 cm (`ON_AISLE_TOL_M`) off the aisle line, for example 0.08 m: it is not on the aisle, so it is joined by a straight spur to the nearest aisle node. The robot then drives to that node and back, which can be a long way on a big hall. Check the station coordinates against the drawing.
- Two aisle lines that cross without a node at the crossing would split the graph in two; the test `test_graph_is_one_connected_piece` guards against it.
- Aisle ends placed on another aisle's line (T-junctions) are added to that aisle's chain, so robots can turn there.
- A shelf placed across an aisle is accepted: the reader does not check obstacles against aisles. Simulated robots would drive through it.
- A station id that happens to match a generated node id (for example `aisle_20_2`) is refused with a message, not silently merged.
- A wrong unit (feet, or minutes in a rate) is not caught: the reader checks ranges, not meaning.

## 6. Diagram

```mermaid
flowchart LR
    J[floor JSON] --> K[check keys and ranges]
    K --> A[aisle nodes at ends and crossings]
    A --> S[station nodes]
    S --> C[chain along each aisle, both ways]
    C --> O[off-aisle stations: spur to nearest node]
    O --> G[FloorGraph and SiteProfile]
```
