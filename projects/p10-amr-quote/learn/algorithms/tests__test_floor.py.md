# Algorithm card: tests/test_floor.py

## 1. Purpose

Proves the floor reader does what the card P10-C1 asks: a good floor loads with the counts the demo expects, missing or wrong values are refused with the key named, both directions of every aisle exist, the graph is one connected piece, and a station on an aisle is joined along it.

## 2. Inputs and outputs

- Input: `examples/floor_small.json`, and small floor dicts or files written into pytest's temporary folder.
- Output: pass or fail per test. Run with `python3 -m pytest projects/p10-amr-quote/tests/test_floor.py -q`.

## 3. Algorithm

1. Load the demo floor and assert its node count (15), edge count (36), obstacle count (4) and site numbers. `tests/test_floor.py:test_good_floor_loads_with_expected_counts`
2. Check every edge has its reverse with the same length, so each aisle is two-way. `tests/test_floor.py:test_every_edge_has_its_reverse_with_the_same_length`
3. Walk the graph from its first node and check every node is reached. `tests/test_floor.py:test_graph_is_one_connected_piece`
4. Check station P1 on aisle A1 is joined only to the aisle nodes at 2 m and 20 m along it. `tests/test_floor.py:test_station_on_aisle_is_joined_along_the_aisle`
5. Check an off-aisle charger is joined once, to the nearest aisle corner, at the straight-line distance. `tests/test_floor.py:test_station_off_aisle_is_joined_to_nearest_aisle_node`
6. Remove a required key, a point, or a station and check the error names it. `tests/test_floor.py:test_missing_key_is_named`
7. Check a station outside the floor, an aisle of zero length, duplicate ids, bad ids, a shelf outside, no dock and bad JSON are each refused with a useful message. `tests/test_floor.py:test_station_outside_floor_is_refused_and_named`

## 4. Parameters and decisions

- The expected counts (15 nodes, 36 edges, 4 shelves) were worked out by hand from the layout and then matched by the run. Coder choice.
- The sample values in the bad-file tests are test data, not a site.

## 5. What breaks

- A test that passes because it reads the same wrong graph twice: the counts are asserted from the layout, not from the code's own output, so a silent change shows as a failed count.
- A test that depends on the order of nodes: the tests look nodes up by id, not by position.

## 6. Diagram

```mermaid
flowchart LR
    E[demo floor] --> L[load_floor]
    B[bad floor files] --> L
    L --> C{counts and names right?}
    C -->|yes| P[pass]
    C -->|no| F[names the failing check]
```
