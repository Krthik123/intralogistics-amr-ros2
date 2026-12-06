# Intralogistics AMR on ROS 2 (simulated)

A simulated autonomous mobile robot (AMR: an industrial robot that drives itself) moves parts in a 31 x 16 m machine
hall: raw-material racks to the conveyor, CNC machines and the press to two assembly lines, with workers and a forklift
moving in the same hall. A fleet order in the VDA 5050 standard (version 3.0.0, over MQTT) starts each job from a web
dashboard, and the robot reports its state back. It slows and stops for obstacles, docks on its charger, and a quote
tool turns its measured speed into a fleet size and a price.

Built on ROS 2 Jazzy, Nav2, slam_toolbox and Gazebo Harmonic, in Docker. **Everything here is simulated.** No real
robot was used, and the slow and stop zones are a software demo, not a certified safety function.

## What is in this repo

| Folder | What it is |
| --- | --- |
| [`projects/poc2-intralogistics-amr/`](https://github.com/Krthik123/intralogistics-amr-ros2/tree/main/projects/poc2-intralogistics-amr) | The robot: worlds and robot model, Nav2 and SLAM settings, the VDA 5050 bridge, mission logic and tests. **Start here.** |
| [`projects/poc-shared/`](https://github.com/Krthik123/intralogistics-amr-ros2/tree/main/projects/poc-shared) | The MQTT broker and the web dashboard (Docker Compose), the message contracts and their tests |
| [`projects/p10-amr-quote/`](https://github.com/Krthik123/intralogistics-amr-ros2/tree/main/projects/p10-amr-quote) | The quote: the fewest robots that serve every order, written up in rupees |
| [`projects/p06x-charger-planner/`](https://github.com/Krthik123/intralogistics-amr-ros2/tree/main/projects/p06x-charger-planner) | When each robot charges and how many chargers the site needs; the quote uses it |

## Run it

On Ubuntu 24.04 with Docker:

```bash
cd projects/poc2-intralogistics-amr
make build                         # once: the Docker image (ROS 2 Jazzy, Gazebo Harmonic, Nav2, slam_toolbox)
bash tools/fetch_fuel_models.sh    # once: the hall's 3D models, about 150 MB, git-ignored
python3 -m venv ~/.venvs/poc2-dashboard && ~/.venvs/poc2-dashboard/bin/pip install -r ../poc-shared/dashboard/requirements.txt  # once
make demo                          # Gazebo + localization + Nav2 + VDA 5050 bridge + dashboard; Ctrl-C stops all
```

Then open http://127.0.0.1:8000 and send an order. `make demo-dry-run` prints every command without starting
anything. The full guide is the
[POC2 README](https://github.com/Krthik123/intralogistics-amr-ros2/blob/main/projects/poc2-intralogistics-amr/README.md).

## Results

All of these were run live in simulation on one PC; the POC2 README gives where each one is recorded.

- **Navigation:** 10/10 goals in the plant hall with the workers and the forklift moving.
- **Obstacle stop:** slowed to 0.12 m/s at about 1.3 m, stopped 0.48-0.49 m from the obstacle (stop zone 0.50 m).
- **Unattended missions:** 5/5 cycles with docking, docked 0.024-0.070 m from the dock pose.
- **Fleet order:** a VDA 5050 order from the dashboard drove the robot between two stations, and its state came back.
- **Real lidar data:** the same SLAM settings mapped the Intel Research Lab from a 2003 recording.
- **Quote:** 3 robots and 1 charger, Rs 76.5 lakh, from the measured 0.21 m/s average speed. Payback is 1,830 months
  at minimum wage, and no scenario pays back in under 36 months. Prices are assumptions; only the speed is measured.

What is not real yet (localization slips, no battery model, a partial VDA 5050, assumed prices) is listed in the
POC2 README, under "What is not real yet".

## Tests

[`ci.yml`](https://github.com/Krthik123/intralogistics-amr-ros2/blob/main/.github/workflows/ci.yml) runs every test
that needs no simulator: the plain-Python tests and the static checks, then a colcon build and test of the four
ROS 2 packages inside the POC2 image. The Gazebo navigation test needs the simulator running, so it runs only on a
PC (`PC_CHECKS.md`, section B11).

## Licence and credits

Apache-2.0: see [`LICENSE`](https://github.com/Krthik123/intralogistics-amr-ros2/blob/main/LICENSE).

The real-lidar map uses the Intel Research Lab log (`intel_lab` in the Radish robotics data set repository).
Thanks go to Dieter Fox for providing this data.

## History

This repository was exported from a private working repository. It keeps the history of these four folders, with
each commit's original date and message.

Author: Karthik Vankadaru.
