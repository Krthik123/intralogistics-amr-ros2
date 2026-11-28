# Algorithm card: tests/test_quote.py

## 1. Purpose

Proves the quote module does what the card says: the rupee grouping is right, the recommendation is the smallest fleet that meets the target, the build refuses empty or mismatched inputs, the report validates against the schema, the same inputs give the same bytes, and the HTML carries the example banner and the ₹ sign and escapes its text.

## 2. Inputs and outputs

- Inputs: hand-built `SearchRow` and `CostResult` values (120 orders an hour, 3 robots), the demo and the empty decisions files, and a temporary folder for the output.
- Outputs: pass or fail per test. Run with `python3 -m pytest projects/p10-amr-quote/tests/test_quote.py -q`.

## 3. Algorithm

1. Check the Indian grouping on known values (150000 to 1,50,000; 12345678 to 1,23,45,678). `tests/test_quote.py:test_inr_uses_indian_grouping_and_the_rupee_sign`
2. Check the recommendation picks the smallest meeting fleet, and is empty when none meets the target. `tests/test_quote.py:test_recommended_is_the_smallest_fleet_that_meets_target`
3. Check the build refuses an empty rupee value, a cost that does not match, and a cost with no fleet meeting target. `tests/test_quote.py:test_build_refuses_when_a_rupee_value_is_empty`
4. Write both files and validate the JSON against the schema. `tests/test_quote.py:test_write_report_writes_both_files_and_json_validates`
5. Write twice and compare the bytes. `tests/test_quote.py:test_same_inputs_give_byte_identical_report`
6. Check the banner, the ₹ sign and a known grouped value on the page, and that the page has no script or outside link. `tests/test_quote.py:test_html_shows_example_banner_and_rupee_sign`
7. Put markup in the site name and check it is escaped. `tests/test_quote.py:test_html_escapes_the_site_name`

## 4. Parameters and decisions

- Test values (120 orders an hour, capex 7,500,000 rupees, 3 robots) are example data for these tests only, not a quote. Coder choice.

## 5. What breaks

- Test passes with a loose schema: the schema check would not catch a bad report. The schema is the one in contracts; the test reads it.
- A test using real rupee numbers: it would pin a figure nobody sourced. None is used.
- Byte comparison that includes a timestamp: it would fail for a reason unrelated to the seed. The report has no timestamp, and this test would catch one.

## 6. Diagram

```mermaid
flowchart LR
    A[hand-built rows] --> B[build_report]
    B --> C{checks}
    C --> D[write_report]
    D --> E[schema test]
    D --> F[byte compare]
    D --> G[HTML checks]
```
