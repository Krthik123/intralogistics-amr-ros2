# Algorithm card: ros2_ws/src/amr_mission/amr_mission/__init__.py

## 1. Purpose

Marks the `amr_mission` folder as a Python package, so `amr_mission.mission_logic` and `amr_mission.mission` can be imported by the tests and by the installed console script.

## 2. Inputs and outputs

Inputs: none. The file is empty and runs no code.

Outputs: none. Its effect is that `import amr_mission` succeeds and the modules inside it can be found by their dotted names.

## 3. Algorithm

1. The file is empty, so Python runs nothing when the package is imported; the modules inside do their own work when they are imported. The code that matters is in the module the package exposes: `ros2_ws/src/amr_mission/amr_mission/mission_logic.py:Mission`
2. When a name such as `amr_mission.mission` is imported, Python finds this folder through the presence of this file and then loads the module named after the dot. `ros2_ws/src/amr_mission/amr_mission/mission.py:main`
3. The console script `mission` (set in setup.py) imports `amr_mission.mission` through this package and calls its `main` function. `ros2_ws/src/amr_mission/amr_mission/mission.py:main`

## 4. Parameters and decisions

None. The file has no values. Its name must match the package name in setup.py and package.xml (amr_mission).

## 5. What breaks

- File deleted: the package stops being a package, and `import amr_mission.mission` fails with a module-not-found error when the console script starts.
- Name typed differently (for example amr-mission with a dash): Python cannot import it, because dashes are not allowed in module names.
- Code added here by mistake: it would run on every import, including in the plain-Python tests, so keep the file empty.

## 6. Diagram

```mermaid
flowchart TD
    P[amr_mission package] --> I[__init__.py: empty marker]
    P --> L[mission_logic.py]
    P --> N[mission.py]
    N --> E[console script: mission]
```
