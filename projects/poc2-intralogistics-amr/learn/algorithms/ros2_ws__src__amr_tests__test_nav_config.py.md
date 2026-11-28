# Algorithm card: ros2_ws/src/amr_tests/test_nav_config.py

## 1. Purpose

Check the navigation files without a simulator: that the YAML loads and has the keys Nav2 needs, that the planner and controller are the ones the plan names, that the safety zones match decisions.yaml, and that the masks are the right size and carry the right values.

## 2. Inputs and outputs

- Inputs: nav2_params.yaml, collision_monitor.yaml, decisions.yaml, keepout_mask.yaml and speed_mask.yaml, and their PGM images (bytes).
- Output: pytest results: pass or fail per test, 10 tests in all, run in about 0.1 s on a laptop.

## 3. Algorithm

1. Read a YAML file into a dictionary, the same way the launch file does. `ros2_ws/src/amr_tests/test_nav_config.py:load`
2. Check that nav2_params.yaml has the 13 required top-level keys, each with a ros__parameters block; a missing node section would leave that node on defaults. `ros2_ws/src/amr_tests/test_nav_config.py:test_nav2_params_load_with_required_keys`
3. Check the planner name is the Smac 2D plugin, the controller is MPPI with the DiffDrive model and 2000 batch samples, and model_dt equals 1 divided by the controller frequency. `ros2_ws/src/amr_tests/test_nav_config.py:test_planner_is_smac_2d_and_controller_is_mppi`
4. Check the keepout and speed filters point at matching info servers and mask topics, so each mask reaches the filter that reads it. `ros2_ws/src/amr_tests/test_nav_config.py:test_filter_masks_are_wired_to_their_info_servers`
5. Check the static Collision Monitor file names both zones with the right actions, and reads the scan topic. `ros2_ws/src/amr_tests/test_nav_config.py:test_collision_monitor_static_file_has_both_zones`
6. Compute the zone reach from decisions.yaml and check it equals the robot front plus the distance, that the stop zone is shorter than the slow zone, and that each zone string parses as at least four corner pairs. `ros2_ws/src/amr_tests/test_nav_config.py:test_zone_points_match_decisions_yaml`
6b. Check that `POC_DECISIONS` (set by docker-compose) is honoured, and that `POC_DECISIONS_FILE` wins over it when both are set. `ros2_ws/src/amr_tests/test_nav_config.py:test_decisions_file_comes_from_poc_decisions_inside_docker`
7. Feed a bad decision (stop 0.5 m, slow 0.4 m) and check it is refused. `ros2_ws/src/amr_tests/test_nav_config.py:test_wrong_zone_order_is_refused`
8. Check the wedge zone spreads wider than the rectangle, and that an unknown shape raises an error. `ros2_ws/src/amr_tests/test_nav_config.py:test_wedge_shape_widens_with_distance`
9. Read the PGM header: the magic number, width, height and maximum value. `ros2_ws/src/amr_tests/test_nav_config.py:_pgm_header`
10. Check each mask file's size matches its YAML resolution (20 m divided by 0.05 m), and that the file length equals the header plus one byte per pixel. `ros2_ws/src/amr_tests/test_nav_config.py:test_masks_have_matching_pgm_and_yaml`
11. Check the speed mask holds only 100 and the decision's percent, and that both are present. `ros2_ws/src/amr_tests/test_nav_config.py:test_speed_mask_values_are_percent_and_free_space_is_full_speed`

## 4. Parameters and decisions

- REQUIRED_NAV2_KEYS: the 13 node sections nav.launch.py starts. Coder choice, matched to the launch file.
- The 20 m mask size and 0.05 m resolution: taken from maps/make_filter_masks.py, so a change there must be made here too.
- The tests read decisions.yaml each time, so a new Karthik decision is checked without editing this file.

## 5. What breaks

- A key renamed in nav2_params.yaml but not in the launch file: test 2 fails, naming the missing section.
- Slow and stop distances swapped in decisions.yaml: test 7 shows the refusal; test 6 fails if the check is removed.
- A mask file regenerated at another resolution: test 10 fails, so the mask is not loaded with the wrong scale.
- Speed mask background set to 0: test 11 fails, since 0 is not an allowed value.
- Test passes but the YAML is still wrong for Nav2: these tests check structure only. Plugin behaviour is proven on the PC in test_navigation.py.

## 6. Diagram

```mermaid
flowchart TD
    Y[YAML files] --> A[key and plugin checks]
    D[decisions.yaml] --> Z[zone checks]
    M[mask files] --> P[size and value checks]
    A --> R[pytest result]
    Z --> R
    P --> R
```
