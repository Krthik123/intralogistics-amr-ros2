# Algorithm card: charger_planner/report.py

## 1. Purpose

Turns the planner result into one HTML page a fleet supervisor can read: the headline recommendation, a chart of loss by charger count, and the full table of runs.

## 2. Inputs and outputs

- build_html: the result dictionary from planner.plan; returns a standalone HTML string with inline SVG, no external files.
- _chart: the curve rows, the tolerance in percent, and the largest charger count; returns an SVG string plus a legend.

## 3. Algorithm

1. Choose the chart's vertical scale from the largest loss shown, with 10 % headroom, and always at least 1 % and the tolerance. `charger_planner/report.py:_chart`
2. Map charger count to horizontal position and loss to vertical position, with the origin at the bottom left. `charger_planner/report.py:_chart`
3. Draw the tolerance as a dashed red line so the crossing point is visible. `charger_planner/report.py:_chart`
4. Draw one coloured line per policy through its loss points, with a marker at each charger count. `charger_planner/report.py:_chart`
5. Write the headline in plain words: buy N chargers and run policy P, or say no count up to the maximum meets the tolerance and give the lowest-loss policy and its charger count; a result with no recommended policy says so instead of failing. `charger_planner/report.py:build_html`
6. Write the per-policy table and the all-runs table, escaping every value that is text. `charger_planner/report.py:build_html`

## 4. Parameters and decisions

- Colours and size are presentation choices in report.py, not decisions.
- The tolerance shown comes from planner.loss_tolerance_pct.

## 5. What breaks

- A loss value that is negative (a policy beats the baseline in a seed) is drawn below the axis; this is real and should be read as "no loss".
- One charger count only: the x-axis divides by zero; the code guards it with a minimum of 1 and the chart still draws.
- Text not escaped: a policy name with angle brackets would break the page; names come from the fixed list, and escape() guards them anyway.

## 6. Diagram

```mermaid
flowchart LR
    A[curves] --> B[scale axes]
    B --> C[tolerance line]
    B --> D[policy lines]
    C --> E[SVG chart]
    D --> E
    F[recommendation] --> G[headline]
    A --> H[tables]
    E --> I[HTML page]
    G --> I
    H --> I
```
