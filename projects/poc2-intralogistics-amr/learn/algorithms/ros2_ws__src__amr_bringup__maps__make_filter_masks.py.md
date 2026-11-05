# Algorithm card: ros2_ws/src/amr_bringup/maps/make_filter_masks.py

## 1. Purpose

Write the two filter masks the robot reads, the keepout mask (no-go areas) and the speed mask (slow areas), as image files plus their map YAML files, so they line up with the depot map.

## 2. Inputs and outputs

- Input: decisions.yaml (through zone_geometry.py), for speed_zone_limit_percent (percent, 30).
- Constants: resolution 0.05 m per pixel; a 20 m by 20 m square; origin (-10 m, -10 m) at the lower-left corner; free value 255 (white); keepout value 0 (black); full speed 100 percent in the speed mask.
- Output: keepout_mask.pgm and speed_mask.pgm, each 400 by 400 pixels, 8-bit grey, binary P5 format (about 160 KB each), plus keepout_mask.yaml and speed_mask.yaml.

## 3. Algorithm

1. Read the P2-3 safety block to get the speed percent, and stop with an error if it is out of range. `ros2_ws/src/amr_bringup/maps/make_filter_masks.py:main`
2. Work out the image side: the 20 m square divided by 0.05 m gives 400 pixels. `ros2_ws/src/amr_bringup/maps/make_filter_masks.py:pixel_count`
3. Make a grid filled with the background value, then paint each rectangle: for every pixel, take its centre in metres and set the pixel when the centre lies inside the rectangle. Row 0 is the top of the image, which is the largest y, because image rows run downward and map y runs upward. `ros2_ws/src/amr_bringup/maps/make_filter_masks.py:fill_rectangles`
4. Write the grid as a P5 file: a three-line text header (format, size, maximum value 255), then one byte per pixel, row by row. `ros2_ws/src/amr_bringup/maps/make_filter_masks.py:write_pgm`
5. Write the matching map YAML next to the image: the image name, the mode, the resolution, and the origin. The keepout file uses trinary mode, so black becomes occupied and white becomes free. The speed file uses raw mode, so the pixel value passes through unchanged as a percent. `ros2_ws/src/amr_bringup/maps/make_filter_masks.py:write_map`
6. Make both masks in one run and print the sizes and the speed limit used. `ros2_ws/src/amr_bringup/maps/make_filter_masks.py:main`

## 4. Parameters and decisions

- RESOLUTION_M = 0.05 and ORIGIN_M = (-10, -10): must equal the depot map from block P2-2, or the masks shift against the walls. Coder choice.
- MASK_SIZE_M = 20: the mask covers the area around the origin. Coder choice; enlarge if the depot is bigger.
- KEEPOUT_RECTANGLES and SPEED_RECTANGLES: placeholder rectangles in metres. Replace them in P2-2 with the real no-go bays and slow aisles. Not Karthik decisions yet.
- speed_zone_limit_percent: 30, from decisions.yaml. Coder default; Karthik can change it.
- FULL_SPEED_PERCENT = 100: the background of the speed mask, meaning no limit. Chosen so that the empty floor never accidentally limits speed to zero.

## 5. What breaks

- Resolution or origin different from the depot map: the no-go bay sits metres from the real shelf, and the robot drives into the shelf or refuses a free aisle.
- Background of the speed mask set to 0: every cell would limit the robot to 0 percent, so it could not move at all. The chosen 100 avoids this.
- Speed percent above 100 or below 0: refused in step 1, so no mask with an impossible value is written.
- Rectangles drawn in pixel units instead of metres: the walls appear in the wrong place, scaled by 20 times.
- Mask written but the map changed: the mask stays at the old size, and the filter reads it against the new map.

## 6. Diagram

```mermaid
flowchart LR
    D[decisions.yaml speed percent] --> M[main]
    M --> P[pixel_count]
    P --> F[fill_rectangles]
    F --> W[write_pgm]
    W --> Y[write_map YAML]
    Y --> O[keepout and speed mask files]
```
