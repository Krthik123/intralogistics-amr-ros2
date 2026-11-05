# Algorithm card: ros2_ws/src/amr_bringup/maps/keepout_mask.yaml

## 1. Purpose

Describe the keepout mask image (black = no-go, white = allowed) so that the map server can load it at the same position and scale as the depot map.

## 2. Inputs and outputs

- Input: keepout_mask.pgm, 400 by 400 pixels, 8-bit grey.
- Output: a map server description: image name, mode, resolution (0.05 m per pixel), origin (-10 m, -10 m, 0 rad) of the lower-left corner, and the occupancy thresholds.

## 3. Algorithm

1. The file names the image beside it, keepout_mask.pgm. `ros2_ws/src/amr_bringup/maps/make_filter_masks.py:write_map`
2. The mode is trinary: each pixel becomes occupied (value near 1), free (near 0) or unknown, using the two thresholds. Black (0) is occupied, which is a lethal keepout cell; white (255) is free. `ros2_ws/src/amr_bringup/maps/make_filter_masks.py:write_map`
3. The resolution and origin place pixel (0,0) at the top-left; the map server converts image rows to map y, the same way the generator wrote them. `ros2_ws/src/amr_bringup/maps/make_filter_masks.py:fill_rectangles`
4. The thresholds: occupied above 0.65, free below 0.196; grey values in between are unknown. `ros2_ws/src/amr_bringup/maps/make_filter_masks.py:write_map`
5. negate 0 means black is dark: a pixel's occupancy is one minus its grey value divided by 255. `ros2_ws/src/amr_bringup/maps/make_filter_masks.py:write_map`

## 4. Parameters and decisions

- resolution 0.05 m and origin (-10, -10): must equal the depot map from P2-2. Coder choice.
- occupied_thresh 0.65 and free_thresh 0.196: the usual ROS map defaults. Coder default.
- mode trinary: needed so that black stays fully occupied. Coder choice.
- The no-go rectangles in the image are placeholders; Karthik does not decide them yet.

## 5. What breaks

- resolution wrong: every no-go bay is scaled, so it covers the wrong shelves.
- origin wrong by one metre: the whole keepout area is shifted, and a real aisle may be blocked while a no-go bay is open.
- mode raw instead of trinary: the black cells keep their grey values, the costmap reads them as small costs rather than lethal, and the robot can enter the keepout area.
- thresholds swapped: white reads as occupied, so the whole floor becomes forbidden and the robot cannot plan a route.

## 6. Diagram

```mermaid
flowchart LR
    I[keepout_mask.pgm] --> M[map server]
    Y[this YAML: resolution, origin, thresholds] --> M
    M --> T[trinary: black lethal, white free]
    T --> F[keepout filter in global costmap]
```
