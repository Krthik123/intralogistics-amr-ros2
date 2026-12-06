# Algorithm card: tools/check_sim_files.py

## 1. Purpose

Catch the file mistakes that are cheap to find without a simulator: a Dockerfile that leaves the apt cache in the image, broken XML in the robot or world, a sensor with no noise, or a sensor topic that the bridge does not forward. It runs in seconds on any machine.

## 2. Inputs and outputs

- Input: `docker/Dockerfile` (text), `models/amr/model.sdf` and `worlds/warehouse.sdf` (XML files).
- Output: a line `sim files OK` and exit 0, or a `FAIL` line per problem and exit 1.
- Units: none. The checker reads text and XML; it does not measure anything physical.

## 3. Algorithm

1. Join each Dockerfile line that ends in a backslash with the line after it, so a multi-line RUN reads as one instruction. `tools/check_sim_files.py:last_run_instruction`
2. Take the last RUN instruction and look for the exact cache clean-up text. If the text is missing, the image keeps the apt lists. `tools/check_sim_files.py:check_dockerfile_cleanup`
3. Parse each SDF file as XML and confirm the root element is `sdf`. A broken tag or a wrong root stops here with the parser's line number. `tools/check_sim_files.py:parse_sdf`
4. For every `sensor` element in the robot model, look for a `noise` tag under it. A sensor with no noise model is a perfect sensor, which hides bugs that real hardware would show. `tools/check_sim_files.py:check_sensor_noise`
5. Read the topics `sim.launch.py` bridges from Gazebo to ROS (an `@` or `[` after the ROS type in each bridge argument; only string constants in the file's syntax tree, so comments do not count), then compare each sensor's topic with them. A mismatch means the ROS side never receives the data. `tools/check_sim_files.py:bridged_sensor_topics`, `check_sensor_noise`
6. Run the checks in order, collect every problem, print them, and set the exit code. `tools/check_sim_files.py:check_sdf_files`

## 4. Parameters and decisions

- `CLEANUP` text: copied from the Dockerfile's last step; change them together. The bridged topics are not copied: they are read from `sim.launch.py`.
- The XML parser: `defusedxml` when installed (it blocks entity attacks), otherwise the standard library. The files are local, so the fallback is safe here.
- No Karthik decision lives here.

## 5. What breaks

- A stale topic list. It happened: the rear lidar (`/scan_rear`, 2026-12-02) was bridged, but the copied list was not updated, so CI failed (2026-12-03). The list is now read from `sim.launch.py`.
- A sensor with a noise tag that is empty: the checker passes but the noise is zero. Read the values in the card for each sensor.
- Parsing only proves the XML is well-formed. It does not prove Gazebo accepts the SDF; that is `gz sdf -k` on the PC.

## 6. Diagram

```mermaid
flowchart LR
    A[Dockerfile] --> B[last RUN ends with cache clean]
    C[model.sdf] --> D[parse XML]
    E[warehouse.sdf] --> D
    D --> F[every sensor has noise]
    F --> G[topic is bridged]
    B --> H[exit 0 or FAIL lines]
    G --> H
```
