"""Gazebo Harmonic warehouse with the AMR: spawn the robot, bridge its sensors and drive topics to ROS 2."""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration, PythonExpression
from launch_ros.actions import Node


def generate_launch_description():
    bringup = get_package_share_directory("amr_bringup")
    gz_sim = get_package_share_directory("ros_gz_sim")
    # world:=warehouse (default) or world:=factory. Both have the same collision boxes, so the saved map fits both.
    worlds = os.path.join(bringup, "worlds")
    world = LaunchConfiguration("world")
    model = os.path.join(bringup, "models", "amr", "model.sdf")
    headless = LaunchConfiguration("headless")

    # "-r" starts the simulation running; "-s" runs the server only (no window) when headless is true.
    gz_args = PythonExpression(
        ["'", worlds, "/' + '", world, "' + '.sdf -r' + (' -s' if '", headless, "' == 'true' else '')"]
    )

    gazebo = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(os.path.join(gz_sim, "launch", "gz_sim.launch.py")),
        launch_arguments={"gz_args": gz_args}.items(),
    )

    spawn_robot = Node(
        package="ros_gz_sim",
        executable="create",
        output="screen",
        arguments=["-file", model, "-name", "amr", "-x", "0.0", "-y", "-4.0", "-z", "0.075"],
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
            "/imu@sensor_msgs/msg/Imu[gz.msgs.IMU",
            "/odom@nav_msgs/msg/Odometry[gz.msgs.Odometry",
            "/cmd_vel@geometry_msgs/msg/Twist]gz.msgs.Twist",
        ],
    )

    # Fixed frames from the robot model: base_link -> laser (0.1 m forward, 0.2 m up), base_link -> imu_link (0.1 m up).
    # Gazebo's own TF from the diff-drive plugin is not bridged, so these are the only base_link children.
    laser_tf = Node(
        package="tf2_ros",
        executable="static_transform_publisher",
        output="screen",
        parameters=[{"use_sim_time": True}],
        arguments=["--x", "0.1", "--y", "0", "--z", "0.2",
                   "--roll", "0", "--pitch", "0", "--yaw", "0",
                   "--frame-id", "base_link", "--child-frame-id", "laser"],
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

    return LaunchDescription([
        DeclareLaunchArgument("world", default_value="warehouse",
                              description="worlds/<name>.sdf to load: warehouse or factory"),
        DeclareLaunchArgument("headless", default_value="false",
                              description="true runs Gazebo without a window"),
        gazebo,
        spawn_robot,
        bridge,
        laser_tf,
        imu_tf,
    ])
