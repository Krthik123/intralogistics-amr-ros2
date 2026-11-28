# Algorithm card: ros2_ws/src/amr_bringup/maps/warehouse.yaml

## 1. Purpose

Tell the Nav2 map server how to read the saved warehouse map image (`warehouse.pgm`, made at gate P2-2 with slam_toolbox): how big a pixel is, where the image sits in the world, and which grey levels mean wall, free floor or unknown.

## 2. Inputs and outputs

- Input: `warehouse.pgm`, a greyscale image, one pixel per 0.05 m.
- Output: the occupancy grid the map server publishes on `/map`, used by AMCL (localization) and the Nav2 costmaps.
- Units: metres per pixel; origin in metres and radians.

## 3. Algorithm

1. localize.launch.py takes this file's path from its `map` launch argument (default `/ros2_ws/src/amr_bringup/maps/warehouse.yaml`) and starts the map server with it. `ros2_ws/src/amr_bringup/launch/localize.launch.py:generate_launch_description`
2. The map server loads `image` relative to this file. `ros2_ws/src/amr_bringup/launch/localize.launch.py:generate_launch_description`
3. Each pixel's darkness p = (255 - grey) / 255 (because `negate: 0`). `ros2_ws/src/amr_bringup/launch/localize.launch.py:generate_launch_description`
4. `mode: trinary`: p above 0.65 (`occupied_thresh`) becomes occupied (100), below 0.196 (`free_thresh`) free (0), in between unknown (-1). `ros2_ws/src/amr_bringup/launch/localize.launch.py:generate_launch_description`
5. The lower-left pixel is placed at world (-8.03, -1.085), heading 0 (`origin`); every other pixel follows at 0.05 m steps. `ros2_ws/src/amr_bringup/launch/localize.launch.py:generate_launch_description`

## 4. Parameters and decisions

- All values were written by `ros2 run nav2_map_server map_saver_cli` at gate P2-2; `resolution` comes from `config/slam.yaml`. Not hand-tuned; not a Karthik decision.

## 5. What breaks

- `origin` edited by hand: the map is shifted against the world, AMCL places the robot on the wrong spot and plans cut through shelves.
- `resolution` changed without re-saving the image: the warehouse looks bigger or smaller than it is.
- `negate: 1`: walls and floor swap; the robot thinks it is inside a solid block.
- `.pgm` file renamed: the map server fails to start and Nav2 never activates.

## 6. Diagram

```mermaid
flowchart LR
    A[warehouse.pgm] --> B[darkness p per pixel]
    B --> C{p over 0.65?}
    C -->|yes| D[occupied]
    C -->|no| E{p under 0.196?}
    E -->|yes| F[free]
    E -->|no| G[unknown]
    D --> H[grid placed at origin, 0.05 m cells]
    F --> H
    G --> H
    H --> I[/map for AMCL and costmaps]
```
