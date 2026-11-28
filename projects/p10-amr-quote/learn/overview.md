# P10 AMR quote: how the whole product fits

One picture of the product. Each box is a file or a step; the arrows are the data that passes between them.

```mermaid
flowchart LR
    F["floor file (JSON)<br/>aisles, stations, docks, orders/h"] --> G["C1: floor graph<br/>+ Gazebo world (SDF)"]
    D["decisions.yaml<br/>every tunable, rupees null until given"] --> V["contracts: load and check"]
    G --> S["C2: fleet simulator<br/>N robots, discrete events"]
    V --> S
    S --> R["search: fewest robots that<br/>serve all orders at target use"]
    V --> C["C2: cost model<br/>capex, labour saved, running cost"]
    R --> C
    C --> Q["C3: quote<br/>report.json"]
    Q --> H["quote.html<br/>one page for the buyer"]
    G --> W["PC check: Gazebo<br/>loads the world"]
```

Reading it: the floor file is the only layout input. The decisions file is the only place a rupee value enters, and the quote refuses to run while one is empty. The simulator never sees rupees. The cost model never sees the floor. The report is the only thing a buyer reads.
