# Algorithm card: tests/test_radish_to_bag.py

## 1. Purpose

Prove the converter's parsing and bag writing on a small synthetic log in the same line layout, without the real Intel log and without a ROS install, so every change to the converter is checked in seconds on any machine.

## 2. Inputs and outputs

Inputs: a synthetic log written by the test into a temporary folder: one comment line, one ODOM line, one FLASER line with three beams, another ODOM line, and a PARAM line that must be ignored. These values are invented for the test; they are not Intel log data.

Outputs: pytest's pass or fail for nine tests. The bag test writes a real bag in the temporary folder and reads it back.

## 3. Algorithm

1. Build the synthetic log file in a temporary folder, and add the converter's `tools` folder to the import path. `tests/test_radish_to_bag.py:sample_log`
2. Check the ODOM parser on one line: x, y, theta, tv, rv and the IPC time come out in the right fields. `tests/test_radish_to_bag.py:test_parse_odom_line`
3. Check the FLASER parser: the three ranges, the odometry pose (the last three of the six pose values) and the IPC time, which is the third-from-last word. `tests/test_radish_to_bag.py:test_parse_flaser_line_takes_odometry_pose_and_ipc_time`
4. Check that comment, PARAM and empty lines are skipped (return nothing). `tests/test_radish_to_bag.py:test_comments_and_other_tags_are_skipped`
5. Check that a FLASER line with the wrong number of fields raises an error that names line 7. `tests/test_radish_to_bag.py:test_wrong_field_count_is_reported_with_line_number`
6. Read the whole sample in file order and check the kinds of records: odometry, scan, odometry. `tests/test_radish_to_bag.py:test_read_records_in_file_order`
7. Check that `--limit` counts lines: the first three lines hold two records, because the first is a comment. `tests/test_radish_to_bag.py:test_read_records_limit_counts_lines_not_records`
8. Check the time split: 1078000000.3 seconds becomes 1078000000 seconds and 300000000 nanoseconds. `tests/test_radish_to_bag.py:test_ros_time_split`
9. Convert the sample to a bag, read the bag back, and check the topics, types, message count (3) and that the timestamps are in order. This is the bag-writing proof for this card. `tests/test_radish_to_bag.py:test_convert_writes_bag_that_reads_back`
10. Build one LaserScan and one Odometry directly and check the frame names, the no-return value (81.83 m becomes inf), the angle span, the yaw quaternion for 90 degrees, and the turn rate. `tests/test_radish_to_bag.py:test_scan_and_odom_messages_have_expected_fields`
11. Hash pin: a log whose SHA-256 differs from the expected one is refused with "does not match"; a saved log whose hash matches is used as is; the pinned value in `decisions.yaml` is a full 64-character hex digest; the command line refuses an `--input` file that is not the pinned log and writes no bag. `tests/test_radish_to_bag.py:test_log_with_wrong_sha256_is_refused`, `test_cli_refuses_a_local_log_that_is_not_the_pinned_file`, `test_existing_log_with_pinned_sha256_is_used`, `test_pinned_sha256_is_a_full_digest`

## 4. Parameters and decisions

- The synthetic values (timestamps near 1078000000 seconds, beam ranges 2.0, 3.5, 81.83) are chosen by the test author so the expected results are easy to check by hand. They are not Intel log values.
- The 81.83 m no-return check uses the converter's own constant, so a change to the sensor limit in the converter is also a change the test sees.
- The test does not read `decisions.yaml` for the log; `convert` does that, and the converter is run with `--input`, so the test is independent of Karthik's choice.

## 5. What breaks

- The field positions in `parse_line` change: step 2 or 3 fails with the field values printed, which points to the exact word.
- The bag writer changes its API (for example the `version` argument): step 9 fails at writing, not at reading, which points to the writer.
- Timestamps not sorted by `convert`: step 9 fails the order check.
- A real Intel log with a different layout would pass these tests and still fail on the PC; the PC check (`PC_CHECKS.md`, heading B8) covers the real file.

## 6. Diagram

```mermaid
flowchart LR
    S[synthetic CARMEN text] --> P[parse_line checks]
    S --> C[convert to bag]
    C --> R[rosbags Reader reads back]
    R --> K{topics, count, order}
    P --> K
    K --> O[pass or fail]
```
