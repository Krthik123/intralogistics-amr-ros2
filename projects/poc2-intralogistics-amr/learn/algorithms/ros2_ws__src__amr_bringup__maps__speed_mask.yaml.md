# Algorithm card: ros2_ws/src/amr_bringup/maps/speed_mask.yaml

## 1. Purpose

Describe the speed mask image, where each pixel holds a speed limit in percent of the robot's maximum speed, so that the map server loads it as raw values.

## 2. Inputs and outputs

- Input: speed_mask.pgm, 400 by 400 pixels, 8-bit grey. Background 100 (full speed), slow aisle 30 (percent, from decisions.yaml).
- Output: a map server description: image name, mode raw, resolution 0.05 m per pixel, origin (-10 m, -10 m, 0 rad), thresholds that are not used in raw mode.

## 3. Algorithm

1. The file names the image beside it, speed_mask.pgm. `ros2_ws/src/amr_bringup/maps/make_filter_masks.py:write_map`
2. Mode raw: the map server passes each pixel value through unchanged, so 30 stays 30 and 100 stays 100. Trinary mode would turn them into occupancy probabilities and lose the numbers. `ros2_ws/src/amr_bringup/maps/make_filter_masks.py:write_map`
3. The costmap's speed filter reads each value as a percent and sets the robot's speed limit there: base 0 plus multiplier 1 times the value. `ros2_ws/src/amr_bringup/launch/nav.launch.py:merged_parameter_file`
4. Resolution and origin match the keepout mask, so both masks line up with the same depot map. `ros2_ws/src/amr_bringup/maps/make_filter_masks.py:fill_rectangles`
5. The thresholds are written for completeness; the raw mode does not use them. `ros2_ws/src/amr_bringup/maps/make_filter_masks.py:write_map`

## 4. Parameters and decisions

- speed_zone_limit_percent 30 (from decisions.yaml, coder default; Karthik has not decided it).
- Background 100 percent: coder choice, so the open floor is not limited by accident.
- resolution 0.05 and origin (-10, -10): must equal the depot map and the keepout mask.
- mode raw: coder choice, required by the percent values.

## 5. What breaks

- Background 0 instead of 100: the whole floor is limited to 0 percent, so the robot cannot move. Check this first if the robot sits still.
- Mode trinary: 30 becomes a grey level near occupied, so the speed filter reads a wrong percent, or nothing.
- Values above 100 in the image: the speed filter may read them as full speed or wrap them, so the aisle limit is lost.
- Resolution mismatch with the keepout mask: the slow aisle sits beside the real aisle rather than in it.

## 6. Diagram

```mermaid
flowchart LR
    I[speed_mask.pgm: 100 floor, 30 aisle] --> M[map server, raw]
    Y[speed_mask.yaml] --> M
    M --> F[speed filter in global costmap]
    F --> L[speed limit topic]
    L --> C[controller limits its speed]
```
