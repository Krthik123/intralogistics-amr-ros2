# Algorithm card: tests/test_cost.py

## 1. Purpose

Checks the rupee arithmetic with hand values, the payback rule (None when net saving is zero or negative), and the refusal when a rupee value is null, so a quote can never print a number from an empty input.

## 2. Inputs and outputs

- Inputs: a fixed site (120 orders per hour, two 8-hour shifts, 300 days) and decisions built in the test with chosen rupee values.
- Output: pytest pass or fail.

## 3. Algorithm

1. Check the tote-move count against the formula by hand: 120 times 16 times 300. `tests/test_cost.py:test_tasks_per_year_follows_the_spec_formula`
2. Check capex, labour saving, running cost, net saving and payback for two robots against hand arithmetic. `tests/test_cost.py:test_cost_arithmetic_with_hand_values`
3. Check payback is `None` when labour saving and running cost are both zero. `tests/test_cost.py:test_payback_is_none_when_net_saving_is_zero`
4. Check payback is `None` when net saving is negative. `tests/test_cost.py:test_payback_is_none_when_net_saving_is_negative`
5. Check the quote refuses, naming the key, when capex or wage is null. `tests/test_cost.py:test_quote_refuses_when_capex_is_null`
6. Check the same refusal on the second entry point. `tests/test_cost.py:test_cost_for_also_refuses_null_rupees`

## 4. Parameters and decisions

- Test rupee values (1,000,000 capex, 200 wage) are test inputs only. They are not market prices and are not in any quote.
- The expected labour saving uses an overhead factor of 1.0 so the hand arithmetic stays simple.

## 5. What breaks

- A wrong unit (seconds not converted to hours) changes labour saving by a factor of 3600 and fails the hand-value test.
- Dropping the null check lets a quote print a number from an empty input; the refusal tests fail.

## 6. Diagram

```mermaid
flowchart LR
    I[hand rupee inputs] --> C[cost.quote_numbers]
    C --> H{matches hand value?}
    H -->|yes| OK[pass]
    N[null input] --> R{refused?}
    R -->|yes| OK
```
