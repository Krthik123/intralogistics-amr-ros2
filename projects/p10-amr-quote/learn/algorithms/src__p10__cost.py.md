# Algorithm card: src/p10/cost.py

## 1. Purpose

Turns a robot count into rupee figures a buyer can read: what the robots cost up front, what human work they save each year, what keeping them running costs, and how many months until the money is back. Every rupee input is typed in by a person in decisions.yaml.

## 2. Inputs and outputs

- Inputs: robot count (whole number), `SiteProfile` (orders per hour, shift hours per day, shifts per day, working days per year), `Decisions` (capex per AMR in INR, operator wage in INR per hour, overhead factor, seconds a person needs per tote move, service fraction per year).
- Output: `CostResult` with capex in INR, labour saving in INR per year, running cost in INR per year, net saving in INR per year, and payback in months (or `None`).
- Refusal: `ValueError` naming the first empty rupee key when a needed value is null.

## 3. Algorithm

1. Refuse to run while a rupee value is null, naming the first one. `src/p10/cost.py:_require_rupee_inputs`
2. Count tote moves per year: orders per hour times operating hours per day (shift length times shifts) times working days. `src/p10/cost.py:tasks_per_year`
3. Capex is robots times the price of one AMR. `src/p10/cost.py:cost_for`
4. Labour saving: tote moves per year times the seconds a person needs per move, converted to hours, times the hourly wage, times the overhead factor. `src/p10/cost.py:cost_for`
5. Running cost: robots times the price of one AMR times the yearly service fraction. `src/p10/cost.py:cost_for`
6. Net saving is labour saving minus running cost. `src/p10/cost.py:cost_for`
7. Payback in months is capex divided by net saving per month; it is `None` when net saving is zero or negative, so no false payback is shown. `src/p10/cost.py:cost_for`
8. The public entry runs the refusal, then the arithmetic. `src/p10/cost.py:quote_numbers`

## 4. Parameters and decisions

- `robot.capex_per_amr_inr` (INR): from a vendor quote. Null until the founder or buyer gives it.
- `labour.operator_wage_inr_per_hour` (INR per paid hour): the buyer's payroll figure. Null until given.
- `labour.overhead_factor` (multiplier, 1 or more): stands in for PF, ESI, bonus and leave. Coder default until the buyer's HR figure.
- `labour.human_seconds_per_task` (s): time one person takes for one move. Coder default; should be timed on the buyer's floor.
- `running.service_pct_of_capex_per_year` (fraction): coder default; a vendor contract replaces it.
- Shift hours is read as the length of one shift, so shifts times shift length gives operating hours. This reading is the coder's, from the floor file's examples.

## 5. What breaks

- Wage typed as a monthly figure instead of per hour: labour saving would be far too large, because the hourly wage is multiplied by hours of a whole year. The decisions file says per hour, and the quote's assumptions list repeats it.
- Overhead below 1: the labour would look cheaper than the wage. `contracts/p10_types.py` refuses it.
- Service set too low: running cost looks free and payback looks too short. The number is shown as an assumption, not hidden.
- Net saving near zero: payback becomes very large and jumps around with small input changes. Shown as is.
- No interest, depreciation, tax, price change or ramp-up is counted, so payback is an optimistic simple division.

## 6. Diagram

```mermaid
flowchart LR
    S[site: orders and shifts] --> T[tote moves per year]
    T --> L[labour saving]
    W[wage x overhead] --> L
    C[robots x capex] --> P[payback]
    C --> R[running cost]
    L --> N[net saving]
    R --> N
    N --> P
```
