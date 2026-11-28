# Algorithm card: src/p10/quote.py

## 1. Purpose

Turns the search result and the rupee figures into one quote: it checks they agree, lists every assumption, and writes the two files a buyer reads, `report.json` (for machines) and `quote.html` (one page for people). It does no simulation and no money arithmetic of its own.

## 2. Inputs and outputs

- Inputs: site name (text), `SiteProfile` (orders per hour, shift hours, shifts a day, working days a year), a list of `SearchRow` (one per fleet size: robots, throughput per hour, mean utilisation 0 to 1, unserved orders, meets target), a `CostResult` or `None`, and `Decisions` (from `decisions.yaml`).
- Outputs: `Report` (dataclass, keys match `contracts/report.schema.json`); two files in the output folder: `report.json` (UTF-8 JSON, 2-space indent) and `quote.html` (one UTF-8 HTML page, no scripts, no links to other sites).
- Units: throughput in tote moves per hour; utilisation as a fraction, shown as a percent; rupees in INR, shown with the ₹ sign and Indian grouping (1,50,000).

## 3. Algorithm

1. Refuse when a rupee value is still empty: the error names the first missing key. `src/p10/quote.py:build_report`
2. Pick the recommended fleet: the smallest robot count whose row says it meets the target. If none does, the recommendation is empty. `src/p10/quote.py:build_report`
3. Check the cost matches the search: a cost must be given exactly when a fleet meets the target, and its robot count must equal the recommendation. A mismatch stops the build rather than printing a wrong quote. `src/p10/quote.py:build_report`
4. Write the list of assumptions: every speed, time, availability, factor and seed used, each marked as a coder default or as a value typed by a person, plus one line saying the rupee values are examples when the decisions file is a demo. `src/p10/quote.py:_assumptions`
5. Save the report to JSON with the same keys as the dataclass, so the schema test can read it. `src/p10/quote.py:write_report`
6. Build the HTML page: an example banner first (when examples are used), the recommended count and the key figures, the search table, the assumptions and the not-real list. Every text value is escaped so a site name cannot inject markup. `src/p10/quote.py:_render_html`
7. Format each rupee amount by grouping digits in threes at the end, then in twos going left (the Indian lakh and crore grouping). `src/p10/quote.py:inr`

## 4. Parameters and decisions

- `NOT_REAL` list: copied from `SPEC.md` section 8, one line each. Decision: the buyer must read it on the page.
- `EXAMPLE_BANNER` text: "EXAMPLE INPUTS, NOT A QUOTE". Set by SPEC.md section 3, shot 3.
- "Demo" detection: the CLI treats a decisions file whose name contains "demo" as example inputs (`src/p10/__main__.py:_cmd_quote`). Coder choice: wrong on the safe side, the page says example.
- `SCHEMA_VERSION` "1": matches the schema's `const`.

## 5. What breaks

- A quote with an empty rupee value: the buyer gets a number built on nothing. The refusal in step 1 stops it.
- A cost for the wrong fleet size: the price is for a different fleet than the search picked. Step 3 stops it.
- Float printing that changes between runs: two runs give different bytes and the seed check fails. The JSON is written from the same dataclass in the same key order, and no timestamp is written.
- Grouping done wrong (1,500,000 instead of 15,00,000): the buyer reads the wrong size of number. Step 7 is checked by a test on known values.
- Unescaped site name: a name with `<` would break the page. Step 6 escapes it.

## 6. Diagram

```mermaid
flowchart LR
    A[search rows] --> B[recommended fleet]
    C[cost result] --> D{cost matches?}
    B --> D
    D --> E[assumptions]
    E --> F[report.json]
    E --> G[quote.html]
```
