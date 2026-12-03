"""Tests for the Radish CARMEN converter. A small synthetic log in the same line layout is used.

The real Intel log is downloaded on the PC (see tools/radish_to_bag.py); this file never needs it.

Run from projects/poc2-intralogistics-amr:
    python3 -m pytest tests/test_radish_to_bag.py -q
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import pytest

POC2_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(POC2_DIR / "tools"))

import radish_to_bag as rb  # noqa: E402

# Two laser lines with three beams each, then the odometry line and a comment line.
SAMPLE = """\
# CARMEN-style sample written for tests, not the Intel log
ODOM 0.10 0.02 0.05 0.30 0.01 0.0 1078000000.100 robot-host 1078000000.200
FLASER 3 2.0 3.5 81.83 1.00 0.50 0.10 0.90 0.40 0.12 1078000000.300 robot-host 1078000000.400
ODOM 0.20 0.03 0.07 0.31 0.02 0.0 1078000000.500 robot-host 1078000000.600
PARAM ignored line type
"""


@pytest.fixture
def sample_log(tmp_path) -> Path:
    path = tmp_path / "sample.clf"
    path.write_text(SAMPLE, encoding="utf-8")
    return path


def test_parse_odom_line():
    record = rb.parse_line("ODOM 0.10 0.02 0.05 0.30 0.01 0.0 1078000000.100 robot-host 1078000000.200")
    assert isinstance(record, rb.OdomRecord)
    assert record.x == pytest.approx(0.10)
    assert record.theta == pytest.approx(0.05)
    assert record.tv == pytest.approx(0.30)
    assert record.rv == pytest.approx(0.01)
    assert record.timestamp == pytest.approx(1078000000.100)


def test_parse_flaser_line_takes_odometry_pose_and_ipc_time():
    record = rb.parse_line(
        "FLASER 3 2.0 3.5 81.83 1.00 0.50 0.10 0.90 0.40 0.12 1078000000.300 robot-host 1078000000.400"
    )
    assert isinstance(record, rb.ScanRecord)
    assert record.ranges == (2.0, 3.5, 81.83)
    assert (record.odom_x, record.odom_y, record.odom_theta) == pytest.approx((0.90, 0.40, 0.12))
    assert record.timestamp == pytest.approx(1078000000.300)


def test_comments_and_other_tags_are_skipped():
    assert rb.parse_line("# header") is None
    assert rb.parse_line("PARAM ignored line type") is None
    assert rb.parse_line("") is None


def test_wrong_field_count_is_reported_with_line_number():
    with pytest.raises(ValueError, match="line 7"):
        rb.parse_line("FLASER 3 2.0 3.5 0.1 0.2 0.3 0.4 0.5 0.6 1.0 host 2.0", 7)


def test_read_records_in_file_order(sample_log):
    records = list(rb.read_records(sample_log))
    kinds = [type(record).__name__ for record in records]
    assert kinds == ["OdomRecord", "ScanRecord", "OdomRecord"]


def test_read_records_limit_counts_lines_not_records(sample_log):
    # line 1 is a comment, so the first 3 lines hold the ODOM and FLASER records only
    assert len(list(rb.read_records(sample_log, limit=3))) == 2


def test_ros_time_split():
    assert rb.to_ros_time(1078000000.3) == (1078000000, 300000000)


def test_convert_writes_bag_that_reads_back(sample_log, tmp_path):
    from rosbags.rosbag2 import Reader

    out = tmp_path / "bag"
    counts = rb.convert(sample_log, out)
    assert counts == {"scan": 1, "odom": 2}

    with Reader(out) as reader:
        topics = {connection.topic: connection.msgtype for connection in reader.connections}
        assert topics == {"/scan": "sensor_msgs/msg/LaserScan", "/odom": "nav_msgs/msg/Odometry"}
        messages = list(reader.messages())
        assert len(messages) == 3
        stamps = [timestamp for _, timestamp, _ in messages]
        assert stamps == sorted(stamps)


def test_scan_and_odom_messages_have_expected_fields():
    from rosbags.typesys import Stores, get_typestore

    typestore = get_typestore(Stores.ROS2_JAZZY)
    scan = rb.build_scan(typestore, rb.ScanRecord(1.0, (2.0, 81.83, 0.5), 0.0, 0.0, 0.0))
    assert scan.header.frame_id == "laser"
    assert scan.ranges[1] == math.inf  # 81.83 m is the no-return value
    assert scan.angle_min == pytest.approx(-math.pi / 2)
    assert scan.angle_increment == pytest.approx(math.pi / 2)

    odom = rb.build_odom(typestore, rb.OdomRecord(2.0, 1.0, 2.0, math.pi / 2, 0.3, 0.1))
    assert odom.child_frame_id == "base_link"
    assert odom.pose.pose.orientation.z == pytest.approx(math.sin(math.pi / 4))
    assert odom.twist.twist.angular.z == pytest.approx(0.1)


def test_log_with_wrong_sha256_is_refused(tmp_path):
    log = tmp_path / "intel.clf"
    log.write_text("ODOM 0 0 0 0 0 0 1.0 host 1.0\n")
    with pytest.raises(SystemExit, match="does not match"):
        rb.download("http://unused.invalid/intel.clf", log, "0" * 64)


def test_existing_log_with_pinned_sha256_is_used(tmp_path):
    import hashlib

    log = tmp_path / "intel.clf"
    log.write_text("ODOM 0 0 0 0 0 0 1.0 host 1.0\n")
    pinned = hashlib.sha256(log.read_bytes()).hexdigest()
    assert rb.download("http://unused.invalid/intel.clf", log, pinned) == log


def test_pinned_sha256_is_a_full_digest():
    pinned = rb.radish_sha256()
    assert len(pinned) == 64 and int(pinned, 16) >= 0


def test_cli_refuses_a_local_log_that_is_not_the_pinned_file(tmp_path):
    log = tmp_path / "intel.clf"
    log.write_text("ODOM 0 0 0 0 0 0 1.0 host 1.0\n")
    with pytest.raises(SystemExit, match="does not match"):
        rb.main(["--input", str(log), "--output", str(tmp_path / "bag")])
    assert not (tmp_path / "bag").exists()
