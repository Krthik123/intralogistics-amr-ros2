# Algorithm card: tools/record_demo_video.sh

## 1. Purpose

Record the 3-4 minute demo video for shipping (ship-plan step 9): start the demo, record the screen, and send one fleet order from the dashboard so the robot visibly drives. **Written, not run yet** (2026-11-29).

Words: **ffmpeg** = a command-line video tool. **x11grab** = its screen-capture input ("This device allows one to capture a region of an X11 display", `man ffmpeg-devices`).

## 2. Inputs and outputs

- Variables: `ROS_DOMAIN_ID`, `GZ_PARTITION` (passed on to the demo), `DASHBOARD_PORT` 8000, `VIDEO_S` 210, `LEAD_S` 10, `READY_TIMEOUT_S` 240, `VIDEO_SIZE` 1920x1080, `FRAMERATE` 30, `OUT` video/poc2-demo.mp4.
- Reads: `amr_mission/config/mission.yaml` for the pick-up and drop-off stations, or `mission_factory.yaml` with `--factory` (CNC 1 output -> assembly line infeed). The sim still shows the warehouse world either way.
- Output: an MP4 file in `video/` (git-ignored). `--dry-run` prints the steps, including the demo's own, and starts nothing.

## 3. Algorithm

1. Pick the mission file (`--factory` = `mission_factory.yaml`, else `mission.yaml`; an unknown flag stops with exit 2) and build the order body from it: pick-up then drop-off, as x, y and heading (theta) in the map frame.
2. Start `tools/demo.sh` in the background in its own process group, so stopping it later also stops the dashboard, with stdin from `/dev/null`: a background job that reads the terminal is stopped by the shell (SIGTTIN) and the recording would hang.
3. Refuse at the start if the dashboard port already answers (it would be someone else's dashboard). Then poll `GET /api/status` every 2 s until `robot_connection` is `ONLINE`, which the bridge publishes (retained) once it is connected; the dashboard itself answers about 40 s earlier, and an order sent then would be lost. Give up after 240 s, or at once if the demo died. A stale ONLINE from an earlier run is cleared: the bridge now publishes a retained OFFLINE when it stops cleanly and CONNECTION_BROKEN as its last will (`mqtt_link.py:stop`). Left: after a hard kill the broker sends the will only when the keep-alive runs out (about 90 s), so wait that long before a rerun on the same broker.
4. Start ffmpeg: grab the whole screen at 30 frames a second for 210 s, encode H.264 (the common MP4 video format).
5. Wait 10 s so the video opens on a still robot, then `POST /api/amr/orders` with the two stations; the dashboard turns it into a VDA 5050 order on MQTT.
6. Wait for ffmpeg to finish and print the file name. On any exit (also a failed order): stop ffmpeg if it still runs (Ctrl-C, so the file is closed properly), then send Ctrl-C to the demo's process group, which runs the demo's cleanup.

## 4. Parameters and decisions

- 210 s = 3.5 minutes, inside the ship plan's 3-4 minutes.
- The order uses the mission placeholders; after ship-plan step 4 it uses the factory stations without a code change.
- Karthik decides the final video length and what is on screen (Gazebo, RViz, dashboard).

## 5. What breaks

- This PC runs a Wayland desktop. x11grab sees X11 windows only; the Gazebo window from Docker is X11, the browser may record black. Untested. Fallback: GNOME's recorder (Ctrl+Shift+Alt+R) with `make demo`.
- Every blocker of `tools/demo.sh` stops this too (the demo's preflight fails, the dashboard never answers, the script exits after the demo dies).
- `VIDEO_SIZE` larger than the screen: ffmpeg refuses to start.
- Disk: 3.5 min at 1080p is roughly 50-200 MB (estimate, not measured).

## 6. Diagram

```mermaid
flowchart LR
    M["mission.yaml or mission_factory.yaml"] -->|stations| O["order body"]
    A["start demo.sh"] --> W{"bridge ONLINE?"}
    W -->|no, 240 s| X["stop"]
    W -->|yes| F["ffmpeg x11grab 210 s"]
    F --> L["wait 10 s"]
    O --> L
    L -->|POST /api/amr/orders| R["robot drives"]
    F -->|done| C["stop demo, cleanup"]
```
