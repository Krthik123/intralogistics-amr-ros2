# Algorithm card: docker/Dockerfile

## 1. Purpose

Build the one container image that every POC2 robot program runs in: ROS 2 Jazzy, Gazebo Harmonic (the simulator), Nav2 (navigation), slam_toolbox (mapping), robot_localization (the position filter) and foxglove_bridge (a viewer link). The PC stays clean; the software lives in the image.

## 2. Inputs and outputs

- Input: the base image `osrf/ros:jazzy-desktop-full-noble` (Ubuntu 24.04 with ROS 2 Jazzy desktop tools, several GB). Input packages come from Ubuntu, ROS and OSRF apt repositories.
- Input: the network, for the apt downloads. About 5 to 8 GB are downloaded and unpacked during the build.
- Output: image `robo-poc2-amr:jazzy`, built by `docker compose -f projects/poc-shared/docker-compose.yml build amr`.
- Units: none inside the file; the image size is the only number that matters (roughly 10 GB, to check on the PC with `docker images`).

## 3. Algorithm

1. Start from the ROS 2 desktop image. Every later step adds to this layer; nothing here rebuilds ROS itself. Checked by `tools/check_sim_files.py:last_run_instruction`, which reads the final step.
2. Keep Gazebo Harmonic if the base image already has it: run `gz sim --version`; when that works, print the version and skip the install. Otherwise add the OSRF apt repository key and list, and install `gz-harmonic`. Checked by `tools/check_sim_files.py:check_dockerfile_cleanup`, the step that ends the Gazebo layer with the cache clean-up.
3. Install the ROS packages in one apt command: `ros-jazzy-ros-gz` (bridge and spawn), Nav2 (`navigation2`, `nav2-bringup`), `slam-toolbox`, `robot-localization`, `foxglove-bridge` and `python3-yaml`. One command means one layer, so the list is installed in one pass. Checked by `tools/check_sim_files.py:check_dockerfile_cleanup`.
4. Clean the apt package-list cache in the same layer (`apt-get clean && rm -rf /var/lib/apt/lists/*`). The lists are megabytes of index data that the running robot never reads, so deleting them in the same layer keeps them out of the image. Checked by `tools/check_sim_files.py:check_dockerfile_cleanup`, which fails the build check if this text is missing from the last step.
5. Set the environment names (`ROS_DISTRO`, `GZ_VERSION`) and the working folder `/ros2_ws`, where compose mounts the workspace. Checked by `tools/check_sim_files.py:last_run_instruction`.

## 4. Parameters and decisions

- Base image tag `jazzy-desktop-full-noble`: fixed by the plan (I2). Changing it changes the ROS version.
- Package list: the coder's choice from the plan. Nav2 1.3.x comes with `navigation2` on Jazzy.
- No Karthik decision lives here.

## 5. What breaks

- A wrong package name: apt stops with "Unable to locate package" and the build fails at that line. The plan marks the names unverified until the first build (gotcha 14).
- The cache clean-up missing: the image is larger by the size of the apt lists, and nothing else breaks.
- Gazebo missing and the OSRF key not reachable: the conditional step fails, and the image has ROS but no simulator.
- Disk full during build: Docker's build cache grows (about 0.6 GB reclaimable, per the plan); `docker builder prune` clears it, after Karthik agrees.
- Build on a slow network: the first build takes 20 to 30 minutes; a rebuild uses the cache from unchanged layers.

## 6. Diagram

```mermaid
flowchart TD
    A[osrf/ros jazzy base] --> B{gz sim present?}
    B -- yes --> C[ROS packages layer]
    B -- no --> D[add OSRF repo, install gz-harmonic] --> C
    C --> E[apt clean and remove lists]
    E --> F[robo-poc2-amr image]
```
