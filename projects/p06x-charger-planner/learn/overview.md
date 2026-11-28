# Charger planner: how the pieces fit

A fleet supervisor decides when each warehouse robot drives to a charger and how many chargers to buy. This project answers both questions with a simulation.

```mermaid
flowchart LR
    A[decisions.yaml] --> B[cli: load and run]
    B --> C[planner: sweep policies x chargers x seeds]
    C --> D[sim: one shift of robots]
    D --> E[battery: energy and charge time]
    D --> F[policies: when to charge]
    C --> G[recommendation]
    G --> H[report: HTML page]
    G --> I[result JSON]
    J[output schema] --> I
```

Read in this order: `contracts/types.py` (the words), `charger_planner/battery.py` (the physics), `charger_planner/policies.py` (the rules), `charger_planner/sim.py` (the shift), `charger_planner/planner.py` (the sweep), `charger_planner/report.py` (the page). Each file has an algorithm card in `learn/algorithms/`.
