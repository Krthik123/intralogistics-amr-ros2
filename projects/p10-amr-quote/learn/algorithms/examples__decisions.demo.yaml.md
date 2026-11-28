# Algorithm card: examples/decisions.demo.yaml

## 1. Purpose

A complete set of decision values for the demo, so the whole tool can run end to end without a real vendor quote. Its rupee values are example numbers typed to show the flow; they are labelled as examples in the file and on the HTML page.

## 2. Inputs and outputs

- Input: none on its own; passed to the command as `--decisions examples/decisions.demo.yaml`.
- Output: the same shape as `contracts/decisions.yaml`, with every rupee value filled (no `null`).

## 3. Algorithm

1. Same keys as the real file, so the same loader reads both. `contracts/p10_types.py:load_decisions`
2. Every rupee value is filled, so the quote is allowed to run; the check that proves it is in the tests. `contracts/p10_types.py:Decisions.missing_for_quote`
3. The demo file is checked by the test suite, so a key cannot drift from the real file. `tests/test_contracts.py:test_demo_decisions_fill_every_rupee_value`

## 4. Parameters and decisions

- `capex_per_amr_inr` 2500000 and `operator_wage_inr_per_hour` 250: EXAMPLE VALUES typed by the lead for the demo. Not sourced, not market prices. Replace by the real figures before any quote leaves the PC.
- Every other value equals the real file's default (coder choice, untested).

## 5. What breaks

- A demo file used as a real quote: the buyer receives example prices. The HTML page and the file header both say EXAMPLE INPUTS to stop this.
- A demo key that drifts from the real file: the loader refuses it, so it fails loudly rather than quietly.

## 6. Diagram

```mermaid
flowchart LR
    D[demo file] --> L[same loader] --> Q[quote runs, marked EXAMPLE]
```
