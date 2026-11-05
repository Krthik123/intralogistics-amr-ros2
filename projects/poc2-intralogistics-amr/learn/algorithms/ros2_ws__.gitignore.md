# Algorithm card: ros2_ws/.gitignore

## 1. Purpose

Keep colcon's build output (`build/`, `install/`, `log/`) out of git. The container writes these folders into the PC's workspace because the workspace is mounted from the host, so without this file they would be committed by mistake.

## 2. Inputs and outputs

- Input: the folder names the container creates when colcon runs.
- Output: git ignores those folders, so `git status` shows only source changes.
- Units: none.

## 3. Algorithm

1. colcon writes three folders into the workspace root: `build/` (compiled and intermediate files), `install/` (the runnable install, with symlinks back to the source), and `log/` (the build log). `tools/check_sim_files.py:main` (the check step that runs before any build)
2. Git matches each pattern against paths from the workspace root. A trailing slash matches folders only. `ros2_ws/src/amr_bringup/launch/sim.launch.py:generate_launch_description` (the launch file in `src/` that must stay tracked; the pattern does not match it)
3. Files under `src/` do not match any pattern, so every source file stays visible to git. Only the three build folders are hidden.

## 4. Parameters and decisions

- Three patterns: `build/`, `install/`, `log/`. Fixed by colcon's default layout.
- No values; no decision lives here.

## 5. What breaks

- A pattern that matches source (for example a folder named `install` inside `src/`): git hides real files. None exists here.
- The file removed: the next `git add -A` commits gigabytes of build output.
- `make clean` removes the same three folders; it does not touch git history.

## 6. Diagram

```mermaid
flowchart LR
    A[colcon build] --> B[build/ install/ log/]
    B --> C[.gitignore]
    C --> D[git ignores them]
    E[src/ source files] --> F[git tracks them]
```
