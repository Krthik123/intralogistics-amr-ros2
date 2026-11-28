# Algorithm card: src/p10/__init__.py

## 1. Purpose

Marks `src/p10` as the Python package that holds the floor reader and the Gazebo world writer. It runs no code, so no step in this card does any work: it only tells Python the folder is a package, so that `from p10.floor import load_floor` works when `src` is on the path.

## 2. Inputs and outputs

- Input: none. Python imports the package when a module inside it is first used.
- Output: none. It has a docstring and no names defined.

## 3. Algorithm

1. The package holds no code. The work is in the floor reader, which this package makes importable: `src/p10/floor.py:load_floor`
2. The Gazebo writer is imported the same way and does its own work: `src/p10/world_sdf.py:graph_to_sdf`

## 4. Parameters and decisions

- None. The package defines no names on purpose, so an import never runs a hidden step.
- Coder choice: the contracts folder is added to the import path inside each module (not here), so the package stays empty.

## 5. What breaks

- A code change added here (a function, a setting) would run on every import of `p10`, and a slow or failing import would then break every tool. Keep it empty.
- If `src` is not on the path (`PYTHONPATH=src`), `import p10` fails with a missing-module error. The test files add `src` themselves.

## 6. Diagram

```mermaid
flowchart LR
    I[import p10] --> P[package p10: no code]
    P --> F[p10.floor]
    P --> W[p10.world_sdf]
```
