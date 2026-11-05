# Algorithm card: contracts/poc1_types.py

## 1. Purpose

Give every POC1 module one shared set of names, sizes and checks, so no two modules disagree about what a part, a tray or a joint is called.

## 2. Inputs and outputs

- Inputs: plain strings from the planner or the dashboard, for example a part name "red_1" or a destination "tray_a"; plain numbers from the eval loop (rates in 0 to 1, counts, seconds).
- Outputs: constant names (observation keys, 6 joint names in JOINT_ORDER, image size 240 x 320 x 3, control rate 30 Hz); a checked SubTask (pick and place) and a checked EvalMetrics record, both convertible to a plain dictionary for JSON.
- Units: joints in radians; rates as fractions from 0 to 1 unless the name says per hour or Hz; times in seconds.

## 3. Algorithm

1. Build a part name from a type and a number, and refuse unknown types or numbers below 1. `contracts/poc1_types.py:part_id`
2. Check a name by splitting it at its last underscore: the left side must be a known type, the right side a whole number of 1 or more. `contracts/poc1_types.py:is_part_id`
3. When a SubTask is created, reject a pick that is not a valid part name and a place that is not one of tray_a, tray_b or reject. `contracts/poc1_types.py:SubTask.__post_init__`
4. Turn a SubTask from its JSON form (pick and place keys) into the object. `contracts/poc1_types.py:SubTask.from_json`
5. Turn a SubTask into its JSON form, so it can be published on omnisort/state. `contracts/poc1_types.py:SubTask.to_json`
6. When an EvalMetrics record is created, reject zero trials, success rates outside 0 to 1, negative interventions and negative rates. `contracts/poc1_types.py:EvalMetrics.__post_init__`
7. Turn an EvalMetrics record into a plain dictionary for publishing on dashboard/metrics. `contracts/poc1_types.py:EvalMetrics.to_json`

## 4. Parameters and decisions

- IMAGE_HEIGHT_PX 240, IMAGE_WIDTH_PX 320, IMAGE_CHANNELS 3: pixels and colour channels per camera image. Set by the coder from the plan (P1-2, 320 x 240 per camera to keep the dataset small). Changing them changes the dataset and the policy input.
- CONTROL_HZ 30: frames per second for recording and for the policy. Set by the plan.
- JOINT_ORDER: the six SO-101 joints in the order the dataset stores them. Set by the coder; the dataset test checks it.
- PART_TYPES red, blue, damaged; TRAY_A, TRAY_B, REJECT_BIN: the scene's parts and bins. Set by the plan (P1-1 scene).
- No Karthik decision lives here; his decisions are in contracts/decisions.yaml.

## 5. What breaks

- A part name typed differently in two modules (for example "red1" and "red_1"): the checker rejects the SubTask at its first use, so the error appears early.
- Image size changed here but not in the recorder: the policy receives the wrong picture shape and its success falls to near zero.
- Joint order changed here but not in the dataset: the arm moves the wrong joints; the dataset test catches it.
- A success rate above 1 published on the dashboard: the metrics check refuses it, so a bug shows as an error, not as a wrong number.

## 6. Diagram

```mermaid
flowchart LR
    P[planner JSON] --> S[SubTask checks]
    S --> L[loop]
    L --> E[EvalMetrics checks]
    E --> D[dashboard/metrics]
    N[names: parts, trays, joints, image size] --> S
    N --> L
```
