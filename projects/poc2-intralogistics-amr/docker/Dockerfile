# POC2 image: ROS 2 Jazzy + Gazebo Harmonic + Nav2 + SLAM + localization + Foxglove.
# Build from projects/poc-shared (docker compose ... build amr). Plan: I2 (osrf/ros tag exists on Docker Hub).
FROM osrf/ros:jazzy-desktop-full-noble

ENV DEBIAN_FRONTEND=noninteractive
SHELL ["/bin/bash", "-o", "pipefail", "-c"]

# Gazebo Harmonic: keep the one in the base image if it is there, otherwise add the OSRF repository.
RUN if gz sim --version >/dev/null 2>&1; then \
        echo "Gazebo already installed: $(gz sim --version | head -n 1)"; \
    else \
        apt-get update && \
        apt-get install -y --no-install-recommends curl gnupg lsb-release ca-certificates && \
        curl -sSL https://packages.osrfoundation.org/gazebo.gpg -o /usr/share/keyrings/pkg-osrf-gazebo.gpg && \
        echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/pkg-osrf-gazebo.gpg] https://packages.osrfoundation.org/gazebo/ubuntu-stable $(lsb_release -cs) main" \
            > /etc/apt/sources.list.d/gazebo-stable.list && \
        apt-get update && \
        apt-get install -y --no-install-recommends gz-harmonic && \
        apt-get clean && rm -rf /var/lib/apt/lists/* ; \
    fi

# ROS 2 packages: ros_gz (Gazebo <-> ROS bridge and spawn), Nav2 (navigation, Collision Monitor, docking),
# slam_toolbox (mapping), robot_localization (EKF), foxglove_bridge (view in Foxglove Studio).
# Package names are unverified until this build runs (plan gotcha 14). Last step: clean apt cache.
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        ros-jazzy-ros-gz \
        ros-jazzy-navigation2 \
        ros-jazzy-nav2-bringup \
        ros-jazzy-slam-toolbox \
        ros-jazzy-robot-localization \
        ros-jazzy-foxglove-bridge \
        python3-yaml && \
    apt-get clean && rm -rf /var/lib/apt/lists/*

# VDA 5050 bridge (amr_vda5050): paho-mqtt 2.x, same pin as poc-shared/dashboard/requirements.txt.
# Not apt python3-paho-mqtt: noble ships 1.6.1, which lacks CallbackAPIVersion (packages.ubuntu.com, 2026-11-29).
# --break-system-packages: Ubuntu 24.04 marks its Python externally managed (PEP 668); fine in a throwaway image.
RUN apt-get update && apt-get install -y --no-install-recommends python3-pip && \
    pip3 install --no-cache-dir --break-system-packages paho-mqtt==2.2.0 && \
    apt-get clean && rm -rf /var/lib/apt/lists/*

ENV ROS_DISTRO=jazzy
ENV GZ_VERSION=harmonic
WORKDIR /ros2_ws
CMD ["bash"]
