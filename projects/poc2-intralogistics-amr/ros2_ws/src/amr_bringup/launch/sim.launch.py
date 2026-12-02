"""Gazebo Harmonic world with the AMR: spawn the robot, bridge its sensors and drive topics to ROS 2.

world:=plant (default) is the Depot factory hall with people and a forklift; plant_static is the same hall
without them (for SLAM mapping); warehouse and factory are the small first worlds.
"""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess, IncludeLaunchDescription, SetEnvironmentVariable
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration, PythonExpression
from launch_ros.actions import Node


def generate_launch_description():
    bringup = get_package_share_directory("amr_bringup")
    gz_sim = get_package_share_directory("ros_gz_sim")
    # warehouse and factory share collision boxes (one map); plant and plant_static share the hall (another map).
    worlds = os.path.join(bringup, "worlds")
    world = LaunchConfiguration("world")
    model = os.path.join(bringup, "models", "amr", "model.sdf")
    headless = LaunchConfiguration("headless")

    # "-r" starts the simulation running; "-s" runs the server only (no window) when headless is true.
    gz_args = PythonExpression(
        ["'", worlds, "/' + '", world, "' + '.sdf -r' + (' -s' if '", headless, "' == 'true' else '')"]
    )

    # Gazebo finds model://Depot, model://Forklift ... in models/fuel (tools/fetch_fuel_models.sh downloads them).
    models = os.path.join(bringup, "models")
    resource_path = SetEnvironmentVariable(
        "GZ_SIM_RESOURCE_PATH",
        os.pathsep.join(p for p in (models, os.path.join(models, "fuel"), os.environ.get("GZ_SIM_RESOURCE_PATH")) if p),
    )
    is_plant = PythonExpression(["'", world, "'.startswith('plant')"])

    gazebo = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(os.path.join(gz_sim, "launch", "gz_sim.launch.py")),
        launch_arguments={"gz_args": gz_args}.items(),
    )

    spawn_robot = Node(
        package="ros_gz_sim",
        executable="create",
        output="screen",
        # The plant spawns at the origin (map frame = world frame); the warehouse at (0, -4) as its map was made.
        arguments=["-file", model, "-name", "amr", "-x", "0.0",
                   "-y", PythonExpression(["'0.0' if ", is_plant, " else '-4.0'"]), "-z", "0.08"],
    )

    # Gazebo topic -> ROS topic: "[" means Gazebo to ROS only; "]" means ROS to Gazebo only.
    bridge = Node(
        package="ros_gz_bridge",
        executable="parameter_bridge",
        output="screen",
        parameters=[{"use_sim_time": True}],
        arguments=[
            "/clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock",
            "/scan@sensor_msgs/msg/LaserScan[gz.msgs.LaserScan",
            "/scan_rear@sensor_msgs/msg/LaserScan[gz.msgs.LaserScan",
            "/imu@sensor_msgs/msg/Imu[gz.msgs.IMU",
            "/odom@nav_msgs/msg/Odometry[gz.msgs.Odometry",
            "/cmd_vel@geometry_msgs/msg/Twist]gz.msgs.Twist",
        ],
    )

    # Fixed frames from models/amr/model.sdf (base_link is the wheel axle, 0.08 m above the floor): the two corner
    # lidars, 0.12 m up (0.20 m above the floor), and the IMU. Gazebo's own TF is not bridged, so these are the only
    # base_link children. Each lidar faces out of its corner: front-left +45 deg, rear-right -135 deg.
    laser_tf = Node(
        package="tf2_ros",
        executable="static_transform_publisher",
        output="screen",
        parameters=[{"use_sim_time": True}],
        arguments=["--x", "0.47", "--y", "0.32", "--z", "0.12",
                   "--roll", "0", "--pitch", "0", "--yaw", "0.785398",
                   "--frame-id", "base_link", "--child-frame-id", "laser"],
    )
    laser_rear_tf = Node(
        package="tf2_ros",
        executable="static_transform_publisher",
        output="screen",
        parameters=[{"use_sim_time": True}],
        arguments=["--x", "-0.47", "--y", "-0.32", "--z", "0.12",
                   "--roll", "0", "--pitch", "0", "--yaw", "-2.356194",
                   "--frame-id", "base_link", "--child-frame-id", "laser_rear"],
    )
    imu_tf = Node(
        package="tf2_ros",
        executable="static_transform_publisher",
        output="screen",
        parameters=[{"use_sim_time": True}],
        arguments=["--x", "0.0", "--y", "0", "--z", "0.1",
                   "--roll", "0", "--pitch", "0", "--yaw", "0",
                   "--frame-id", "base_link", "--child-frame-id", "imu_link"],
    )

    # The forklift (worlds/plant.sdf) drives to whichever end it is sent; this loop alternates the two ends.
    # Targets are positions, so wall-clock timing here cannot make it drift.
    forklift_driver = ExecuteProcess(
        condition=IfCondition(PythonExpression(["'", world, "' == 'plant'"])),
        cmd=["bash", "-c",
             "sleep 15; while true; do for target in 5.8 0.0; do "
             "gz topic -t /forklift/target -m gz.msgs.Double -p \"data: $target\"; sleep 30; done; done"],
        output="log",
    )

    return LaunchDescription([
        DeclareLaunchArgument("world", default_value="plant",
                              description="worlds/<name>.sdf to load: plant, plant_static, warehouse or factory"),
        DeclareLaunchArgument("headless", default_value="false",
                              description="true runs Gazebo without a window"),
        resource_path,
        gazebo,
        spawn_robot,
        bridge,
        laser_tf,
        laser_rear_tf,
        imu_tf,
        forklift_driver,
    ])
