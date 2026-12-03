"""Convert the Intel Research Lab laser + odometry log (Radish, CARMEN format) to a ROS 2 bag.

Output topics:
    /scan   sensor_msgs/msg/LaserScan   from FLASER lines (frame_id laser)
    /odom   nav_msgs/msg/Odometry       from ODOM lines   (frame_id odom, child base_link)
The bag is written with the pure-Python rosbags writer, so no ROS install is needed to write
it. Replaying it (ros2 bag play) needs ROS 2 Jazzy, which runs in the Docker image on the PC.
The bag holds no /tf: on replay the EKF of slam.launch.py makes odom -> base_link from /odom, and a
static base_link -> laser transform must be published by hand (see the card, section 5).

Licence: the Radish site (https://radish.sourceforge.net/, fetched 2026-11-05) says the data
sets are made available under the Creative Commons Attribution Licence and asks for credit
to the original authors. The log is downloaded at run time and never committed.

Run from projects/poc2-intralogistics-amr:
    python3 tools/radish_to_bag.py --download --output data/radish/intel_bag
    python3 tools/radish_to_bag.py --input data/radish/intel.clf --output data/radish/intel_bag --limit 500

Which log is used comes from decisions.yaml, p2_5_real_log (only intel_lab is built here).
"""

from __future__ import annotations

import argparse
import hashlib
import math
import os
import shutil
import sys
import tempfile
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

import numpy as np

POC2_DIR = Path(__file__).resolve().parents[1]
DECISIONS_FILE = POC2_DIR.parent / "poc-shared" / "contracts" / "decisions.yaml"
DATA_DIR = POC2_DIR / "data" / "radish"

# Sensor facts for the Intel log. They are not Karthik decisions. Checked on the PC on 2026-12-03 against the
# downloaded log (sha256 8db0ad62...): its only PARAM lines are robot_frontlaser_offset 0.0 and
# robot_rearlaser_offset 0.0 (so base_link -> laser is a zero transform); every FLASER line has 180 readings.
LASER_FRAME = "laser"
ODOM_FRAME = "odom"
BASE_FRAME = "base_link"
# The log's no-return value is 81.83 m: 68,313 of 2,453,580 readings are exactly 81.83 and none lie between
# 30 m and 81.83 m (PC, 2026-12-03). The first guess, 81.91, let all of them through as fake hits 81.8 m away.
LASER_RANGE_MAX_M = 81.83  # readings at or beyond this are stored as inf (no return)
LASER_FOV_RAD = math.pi  # 180 degrees, centred on the front (-90 to +90 degrees)

SCAN_TOPIC = "/scan"
ODOM_TOPIC = "/odom"
SCAN_TYPE = "sensor_msgs/msg/LaserScan"
ODOM_TYPE = "nav_msgs/msg/Odometry"


@dataclass(frozen=True)
class ScanRecord:
    timestamp: float  # seconds, the IPC time from the log (last but two fields of the line)
    ranges: tuple[float, ...]  # metres, one per beam, in beam order
    odom_x: float  # the odometry pose stored with the scan, metres and radians
    odom_y: float
    odom_theta: float


@dataclass(frozen=True)
class OdomRecord:
    timestamp: float
    x: float  # metres, odometry frame
    y: float
    theta: float  # radians
    tv: float  # translational velocity, m/s
    rv: float  # rotational velocity, rad/s


def decision(key: str) -> str:
    """Read one value from decisions.yaml."""
    import yaml

    with DECISIONS_FILE.open(encoding="utf-8") as handle:
        return yaml.safe_load(handle)[key]


def radish_url() -> str:
    return decision("b8_real_data_settings")["radish_intel_log_url"]


def radish_sha256() -> str:
    return decision("b8_real_data_settings")["radish_intel_log_sha256"]


def verify_sha256(path: Path, expected: str) -> str:
    """Refuse a log whose SHA-256 differs from the pinned one (the download is plain http, so it is not authenticated)."""
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    print(f"sha256 {digest}  {path}")
    if digest != expected.lower():
        raise SystemExit(f"{path}: sha256 {digest} does not match the pinned {expected} (decisions.yaml); not using it")
    return digest


def download(url: str, destination: Path, expected_sha256: str) -> Path:
    """Fetch the log once, then check it against the pinned SHA-256. A bad download is deleted."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.is_file():
        print(f"using existing {destination}")
        verify_sha256(destination, expected_sha256)
        return destination
    print(f"downloading {url}")
    # A staging file of its own per run, so two runs at once never verify or rename each other's bytes.
    handle, name = tempfile.mkstemp(prefix=destination.name + ".", suffix=".part", dir=destination.parent)
    partial = Path(name)
    try:
        with urllib.request.urlopen(url, timeout=120) as response, os.fdopen(handle, "wb") as out:
            shutil.copyfileobj(response, out)
        verify_sha256(partial, expected_sha256)
        partial.replace(destination)
    finally:
        partial.unlink(missing_ok=True)  # gone already after a successful replace
    return destination


def parse_line(line: str, line_number: int = 0) -> ScanRecord | OdomRecord | None:
    """Parse one CARMEN line. Returns None for lines this converter does not use.

    FLASER: n, n range values, x y theta (laser pose), odom_x odom_y odom_theta, then
            ipc_timestamp ipc_hostname logger_timestamp
    ODOM:   x y theta tv rv accel, then ipc_timestamp ipc_hostname logger_timestamp
    """
    tokens = line.split()
    if not tokens or tokens[0].startswith("#"):
        return None
    tag = tokens[0]
    try:
        if tag == "FLASER":
            count = int(tokens[1])
            ranges_end = 2 + count
            ranges = tuple(float(value) for value in tokens[2:ranges_end])
            pose = [float(value) for value in tokens[ranges_end + 3 : ranges_end + 6]]
            timestamp = float(tokens[-3])
            if len(ranges) != count or len(tokens) < ranges_end + 9:
                raise ValueError("wrong number of fields")
            return ScanRecord(timestamp, ranges, pose[0], pose[1], pose[2])
        if tag == "ODOM":
            x, y, theta, tv, rv = (float(value) for value in tokens[1:6])
            timestamp = float(tokens[-3])
            return OdomRecord(timestamp, x, y, theta, tv, rv)
    except (ValueError, IndexError) as error:
        raise ValueError(f"line {line_number}: cannot parse {tag} ({error}): {line.strip()[:120]}") from error
    return None


def read_records(path: Path, limit: int | None = None) -> Iterator[ScanRecord | OdomRecord]:
    """Yield the FLASER and ODOM records of the file, at most `limit` lines read."""
    with path.open(encoding="utf-8", errors="replace") as handle:
        for number, line in enumerate(handle, start=1):
            if limit is not None and number > limit:
                break
            record = parse_line(line, number)
            if record is not None:
                yield record


def to_ros_time(timestamp: float) -> tuple[int, int]:
    """Seconds as float to (sec, nanosec) for builtin_interfaces/Time."""
    total_ns = round(timestamp * 1e9)
    return total_ns // 1_000_000_000, total_ns % 1_000_000_000


def build_scan(typestore, record: ScanRecord):
    """LaserScan message: beams evenly spread over the field of view, angle 0 straight ahead."""
    count = len(record.ranges)
    sec, nanosec = to_ros_time(record.timestamp)
    ranges = np.asarray(record.ranges, dtype=np.float32)
    ranges[ranges >= LASER_RANGE_MAX_M] = np.inf
    header = typestore.types["std_msgs/msg/Header"](
        stamp=typestore.types["builtin_interfaces/msg/Time"](sec=sec, nanosec=nanosec),
        frame_id=LASER_FRAME,
    )
    return typestore.types[SCAN_TYPE](
        header=header,
        angle_min=-LASER_FOV_RAD / 2,
        angle_max=LASER_FOV_RAD / 2,
        angle_increment=LASER_FOV_RAD / max(count - 1, 1),
        time_increment=0.0,
        scan_time=0.0,
        range_min=0.0,
        range_max=LASER_RANGE_MAX_M,
        ranges=ranges,
        intensities=np.zeros(0, dtype=np.float32),
    )


def build_odom(typestore, record: OdomRecord):
    """Odometry message: planar pose, quaternion built from yaw only, twist from tv and rv."""
    sec, nanosec = to_ros_time(record.timestamp)
    stamp = typestore.types["builtin_interfaces/msg/Time"](sec=sec, nanosec=nanosec)
    point = typestore.types["geometry_msgs/msg/Point"](x=record.x, y=record.y, z=0.0)
    quaternion = typestore.types["geometry_msgs/msg/Quaternion"](
        x=0.0, y=0.0, z=math.sin(record.theta / 2), w=math.cos(record.theta / 2)
    )
    pose = typestore.types["geometry_msgs/msg/PoseWithCovariance"](
        pose=typestore.types["geometry_msgs/msg/Pose"](position=point, orientation=quaternion),
        covariance=np.zeros(36, dtype=np.float64),
    )
    twist = typestore.types["geometry_msgs/msg/TwistWithCovariance"](
        twist=typestore.types["geometry_msgs/msg/Twist"](
            linear=typestore.types["geometry_msgs/msg/Vector3"](x=record.tv, y=0.0, z=0.0),
            angular=typestore.types["geometry_msgs/msg/Vector3"](x=0.0, y=0.0, z=record.rv),
        ),
        covariance=np.zeros(36, dtype=np.float64),
    )
    return typestore.types[ODOM_TYPE](
        header=typestore.types["std_msgs/msg/Header"](stamp=stamp, frame_id=ODOM_FRAME),
        child_frame_id=BASE_FRAME,
        pose=pose,
        twist=twist,
    )


def convert(input_path: Path, output_dir: Path, limit: int | None = None) -> dict[str, int]:
    """Write the bag. Records are sorted by time first, because a bag must be in time order."""
    from rosbags.rosbag2 import Writer
    from rosbags.typesys import Stores, get_typestore

    if decision("p2_5_real_log") != "intel_lab":
        raise SystemExit("p2_5_real_log is not intel_lab; this converter only builds the Intel log")
    if output_dir.exists():
        raise SystemExit(f"{output_dir} exists; remove it or pick another --output")

    typestore = get_typestore(Stores.ROS2_JAZZY)
    records = sorted(read_records(input_path, limit), key=lambda record: record.timestamp)
    counts = {"scan": 0, "odom": 0}
    with Writer(output_dir, version=9) as writer:
        scan_conn = writer.add_connection(SCAN_TOPIC, SCAN_TYPE, typestore=typestore)
        odom_conn = writer.add_connection(ODOM_TOPIC, ODOM_TYPE, typestore=typestore)
        for record in records:
            if isinstance(record, ScanRecord):
                message = build_scan(typestore, record)
                connection, key = scan_conn, "scan"
            else:
                message = build_odom(typestore, record)
                connection, key = odom_conn, "odom"
            stamp_ns = round(record.timestamp * 1e9)
            writer.write(connection, stamp_ns, typestore.serialize_cdr(message, connection.msgtype))
            counts[key] += 1
    return counts


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--input", type=Path, help="a local CARMEN log, for example intel.clf")
    source.add_argument("--download", action="store_true", help="fetch the log from decisions.yaml first")
    parser.add_argument("--output", type=Path, required=True, help="bag directory to create")
    parser.add_argument("--limit", type=int, default=None, help="read only the first N lines (for a quick run)")
    args = parser.parse_args(argv)

    if args.input:  # only the Intel log is built here, so a local copy must be the pinned file too
        input_path = args.input
        verify_sha256(input_path, radish_sha256())
    else:
        input_path = download(radish_url(), DATA_DIR / "intel.clf", radish_sha256())
    counts = convert(input_path, args.output, args.limit)
    print(f"wrote {args.output}: {counts['scan']} scans on {SCAN_TOPIC}, {counts['odom']} odometry messages on {ODOM_TOPIC}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
