# Algorithm card: <file path, for example contracts/poc1_types.py>

Copy this file to `learn/algorithms/<path with / replaced by __>.md` inside the POC folder.
For example, `omnisort/expert.py` gets `learn/algorithms/omnisort__expert.py.md`.
Every card has the six sections below, in this order. `tools/check_learning_coverage.py`
fails when a section is missing, when a numbered step has no pointer, or when a pointer
names a function that does not exist. It cannot judge depth; the Tutor does that.

Write in plain words. Give the physical meaning, not only the function names.
A card that only says "read image, ask VLM, return tasks" is sent back.

## 1. Purpose

One line: what this file is for, in plain words.

## 2. Inputs and outputs

List each input and output with its shape and unit. Examples:
- joint angles: 6 values, radians, in JOINT_ORDER
- velocity command: [vx, vy, wz], metres per second and radians per second
- two images: 240 x 320 x 3, uint8, 30 Hz

## 3. Algorithm

Numbered steps in plain words. Each step ends with a pointer in backticks to the function
that does it, written as `file.py:function`. The file is relative to the POC folder, and the
function is a top-level function or `Class.method`. Name the mechanism when the step does
maths or physics. For example:

1. Solve for joint speeds that move the gripper toward the target, with a small damping term
   so the arm does not jerk near a singular pose. `omnisort/expert.py:solve_step`
2. Try about 2,000 random speed sequences, score each by cost, and average the best ones.
   `omnisort/planner.py:score_candidates`

## 4. Parameters and decisions

For each value: name, unit, where it is set (a `decisions.yaml` key or a config file), and
who chose it (default by the coder, or Karthik's decision in block P1-1 and so on).

## 5. What breaks

For each parameter or step, the physical failure when it is wrong. Example:
- damping too high: the arm stops short of the part.

## 6. Diagram

One Mermaid flow or sequence diagram, at most 14 nodes, `LR` for flows and `TD` for layers.

```mermaid
flowchart LR
    A[input] --> B[step] --> C[output]
```
