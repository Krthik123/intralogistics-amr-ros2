# Algorithm card: tests/test_factory_quote.py

## 1. Purpose

Prove that the POC2 factory inputs give the expected answer (3 robots, 1 charger, the hand-worked rupees; plant v2 floor at the measured 0.21 m/s since 2026-12-03), that the saved quote page is current, and that an input with a bad or missing source is refused.

## 2. Inputs and outputs

- Input: `quote/factory_inputs.yaml`, `quote/factory-quote.md`, and the tool `tools/factory_quote.py`.
- Output: pytest results, 12 tests. Plain Python (PyYAML and pytest), no ROS, no simulator, under 1 s.
- Run: `python3 -m pytest projects/poc2-intralogistics-amr/tests/test_factory_quote.py -q` from the repo root.

## 3. Algorithm

1. Load the inputs once for all tests and build the quote once. `tests/test_factory_quote.py:entries`, `tests/test_factory_quote.py:quote`
2. Every entry has a unit and a source; the floor and the speed are sourced; AMR price, wage, overhead and shift length cite `quote/sources.md`; the charger price is still assumed; exactly 33 entries are assumed. `tests/test_factory_quote.py:test_only_poc2_facts_and_cited_prices_are_marked_sourced`
2b. Every cited `sources.md` line says OFFICIAL or SECOND-HAND (or is the overhead sum). `tests/test_factory_quote.py:test_second_hand_sources_say_so`
3. Pin the simulator answers: the search tried 1, 2 then 3 robots, 1 and 2 robots left moves unserved, 3 robots and 1 charger were chosen, and the charger tolerance was met. These are regression numbers from the seeded runs. `tests/test_factory_quote.py:test_poc2_plant_needs_three_robots_and_one_charger`
4. Check the rupees against a formula written out by hand in the test, not copied from the code: 192,000 moves a year x 90 s / 3600 x Rs 105 an hour x 1.29 = Rs 6,50,160 saved; capex Rs 75,00,000 + Rs 1,50,000; net Rs 50,160 a year; payback about 1830.1 months. `tests/test_factory_quote.py:test_rupees_match_the_hand_formula`
5. Check the busy time per move is about 3 minutes (192.5 s on 2026-12-03: two 20 s stops plus about 29 m of pick-to-drop and empty driving at the measured 0.21 m/s, slowed by 92 % availability); the test allows 43-240 s. `tests/test_factory_quote.py:test_busy_time_per_move_is_drive_plus_two_stops`
6. Rebuild the page in memory and compare it with the saved file; check the warning and the total. Run `--check` mode too. `tests/test_factory_quote.py:test_saved_page_is_up_to_date`
7. Write broken copies of the inputs to a temporary folder and expect a refusal: no source, a cited line that does not hold the value, a source that is neither "assumed" nor a file line, a cited file that does not exist. `tests/test_factory_quote.py:test_a_source_line_that_does_not_hold_the_value_is_refused`

## 4. Parameters and decisions

- The pinned counts (3 robots, 1 charger) depend on the seeds in the inputs file (p10 seed 1, p06x seeds 0-4). Changing a seed or an input should fail this test; then rebuild the page and update the numbers on purpose.
- The rupee check uses the same assumed prices as the inputs file, so it tests the arithmetic, not the prices.

## 5. What breaks

- Inputs changed but the page not rebuilt: `test_saved_page_is_up_to_date` fails with "run make quote".
- p10 or p06x not in the branch: the import of the tool fails and every test errors.
- PyYAML missing: the tests cannot start (it is installed on the PC and in the ROS image).

## 6. Diagram

```mermaid
flowchart LR
    I["factory_inputs.yaml"] --> B["build quote once"]
    B --> R["3 robots, 1 charger"]
    B --> H["rupees = hand formula"]
    B --> P["page = saved page"]
    X["broken input copies"] -->|expect refusal| E["4 refusal tests"]
```
