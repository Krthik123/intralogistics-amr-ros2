#!/usr/bin/env bash
# Record the POC2 demo video (ship-plan step 9: a 3-4 minute video). Written 2026-11-29. Does not work on Wayland, see below.
#
# Order:
#   1. start tools/demo.sh in the background (it sets ROS_DOMAIN_ID and GZ_PARTITION for every sim command)
#   2. wait until the dashboard answers on /api/status
#   3. start the screen recording (ffmpeg x11grab)
#   4. after LEAD_S seconds, send one VDA 5050 order from the dashboard: machine pick-up -> drop-off,
#      with the stations read from amr_mission/config/mission.yaml, or with --factory from
#      amr_mission/config/mission_factory.yaml (CNC 1 output -> assembly line infeed, step 4 draft).
#      Note: sim.launch.py still loads worlds/warehouse.sdf. The factory stations are valid there (both worlds have
#      the same collision boxes, so the same saved map), but the video shows warehouse shelves until sim.launch.py
#      can load worlds/factory.sdf.
#   5. stop when the recording ends (VIDEO_S seconds), then stop the demo (its cleanup runs)
#
# ffmpeg manual (man ffmpeg-devices, x11grab): "X11 video input device." ... "This device allows one to capture
# a region of an X11 display." Example: "ffmpeg -f x11grab -framerate 25 -video_size cif -i :0.0 out.mpg".
# Caution: this PC's desktop is a Wayland session; x11grab sees only X11 (XWayland) windows, so the Gazebo
# window (X11 from Docker) should appear but the browser may record black. Tested 2026-12-04 on the PC: x11grab of :0
# recorded a fully black frame (only the cursor), with Gazebo open. So this script does NOT work on this PC as is.
# Use GNOME's own screen recorder (Ctrl+Shift+Alt+R) while `make demo` runs, or record Gazebo's view and a headless
# browser separately and join them. Karthik, 2026-12-04: he makes the video later, himself or with AI.
#
# Usage: tools/record_demo_video.sh [--dry-run] [--factory] [--help]
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export ROS_DOMAIN_ID="${ROS_DOMAIN_ID:-42}"
export GZ_PARTITION="${GZ_PARTITION:-poc2-demo}"
DASHBOARD_PORT="${DASHBOARD_PORT:-8000}"
export DASHBOARD_PORT
VIDEO_S="${VIDEO_S:-210}"                 # 3.5 minutes
LEAD_S="${LEAD_S:-10}"                    # seconds of idle robot before the order is sent
READY_TIMEOUT_S="${READY_TIMEOUT_S:-240}" # seconds to wait for the dashboard
VIDEO_SIZE="${VIDEO_SIZE:-1920x1080}"
FRAMERATE="${FRAMERATE:-30}"
GRAB_DISPLAY="${DISPLAY:-:0}"
OUT="${OUT:-$HERE/video/poc2-demo.mp4}"
MISSION_DIR="$HERE/ros2_ws/src/amr_mission/config"
MISSION="$MISSION_DIR/mission.yaml"
DRY_RUN=0

for arg in "$@"; do
  case "$arg" in
    --dry-run) DRY_RUN=1 ;;
    --factory) MISSION="$MISSION_DIR/mission_factory.yaml" ;;
    -h|--help) sed -n '2,22p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "unknown argument: $arg (try --help)" >&2; exit 2 ;;
  esac
done

run() {
  printf '+'; printf ' %q' "$@"; printf '\n'
  if (( DRY_RUN == 0 )); then "$@"; fi
}
note() { echo "# $*"; }

# The order body: pick_up then drop_off from the mission file (map frame, metres and radians).
# A missing file, station or coordinate stops the script here (set -e), before anything starts.
ORDER_JSON="$(python3 - "$MISSION" <<'EOF'
import json, sys, yaml
stations = yaml.safe_load(open(sys.argv[1], encoding="utf-8"))["stations"]
print(json.dumps({"stations": [
    {"x": stations[name]["x"], "y": stations[name]["y"], "theta": stations[name]["yaw"]}
    for name in ("pick_up", "drop_off")
]}))
EOF
)"

note "order from $(basename "$MISSION"): $ORDER_JSON"
note "recording: ROS_DOMAIN_ID=$ROS_DOMAIN_ID GZ_PARTITION=$GZ_PARTITION ${VIDEO_S}s at ${VIDEO_SIZE}@${FRAMERATE} to $OUT"
if (( DRY_RUN == 1 )); then
  note "dry run: commands are printed, nothing is started. The demo's own sequence follows."
  note "1. start the demo in the background; its own commands, from tools/demo.sh --dry-run:"
  printf '+ bash %q &\n' "$HERE/tools/demo.sh"
  bash "$HERE/tools/demo.sh" --dry-run | sed 's/^/    /'
  note "2. wait (up to ${READY_TIMEOUT_S}s) until /api/status shows robot_connection ONLINE, i.e. the bridge is up"
  run curl -sf "http://127.0.0.1:$DASHBOARD_PORT/api/status"
  note "3. record the screen"
  run ffmpeg -y -f x11grab -video_size "$VIDEO_SIZE" -framerate "$FRAMERATE" -i "$GRAB_DISPLAY" -t "$VIDEO_S" \
    -c:v libx264 -preset veryfast -pix_fmt yuv420p "$OUT"
  note "4. after ${LEAD_S}s, send the order"
  run curl -sf -X POST "http://127.0.0.1:$DASHBOARD_PORT/api/amr/orders" -H "Content-Type: application/json" -d "$ORDER_JSON"
  note "5. when the recording ends, stop the demo (its cleanup stops the stack container)"
  exit 0
fi

command -v ffmpeg >/dev/null || { echo "missing: ffmpeg" >&2; exit 1; }
if curl -s -o /dev/null "http://127.0.0.1:$DASHBOARD_PORT/" 2>/dev/null; then
  echo "port $DASHBOARD_PORT already answers before the demo started; stop that dashboard first" >&2
  exit 1
fi
mkdir -p "$(dirname "$OUT")"

note "1. start the demo in the background"
set -m                       # job control: the demo gets its own process group, so Ctrl-C reaches uvicorn too
# stdin from /dev/null: in its own process group the demo is not the terminal's foreground job, so a
# `compose run` that reads the terminal would be stopped by SIGTTIN and hang the recording (CodeRabbit).
bash "$HERE/tools/demo.sh" </dev/null &
DEMO_PID=$!
set +m
FFMPEG_PID=""
stop_all() {
  if [[ -n "$FFMPEG_PID" ]] && kill -0 "$FFMPEG_PID" 2>/dev/null; then
    kill -INT "$FFMPEG_PID" 2>/dev/null || true   # ffmpeg closes the file cleanly on SIGINT
    wait "$FFMPEG_PID" 2>/dev/null || true
  fi
  kill -INT -- "-$DEMO_PID" 2>/dev/null || true
  wait "$DEMO_PID" 2>/dev/null || true
}
trap stop_all EXIT

note "2. wait (up to ${READY_TIMEOUT_S}s) until /api/status shows robot_connection ONLINE, i.e. the bridge is up"
# The dashboard answers ~40 s before the bridge starts; the bridge publishes a retained ONLINE connection message.
deadline=$(( SECONDS + READY_TIMEOUT_S ))
until curl -sf "http://127.0.0.1:$DASHBOARD_PORT/api/status" 2>/dev/null | grep -q '"robot_connection": *"ONLINE"'; do
  kill -0 "$DEMO_PID" 2>/dev/null || { echo "the demo stopped before the bridge came up" >&2; exit 1; }
  (( SECONDS < deadline )) || { echo "bridge not ONLINE after ${READY_TIMEOUT_S}s" >&2; exit 1; }
  sleep 2
done

note "3. record the screen"
GRAB=(ffmpeg -y -f x11grab -video_size "$VIDEO_SIZE" -framerate "$FRAMERATE" -i "$GRAB_DISPLAY" -t "$VIDEO_S"
  -c:v libx264 -preset veryfast -pix_fmt yuv420p "$OUT")
printf '+'; printf ' %q' "${GRAB[@]}"; printf ' &\n'
"${GRAB[@]}" &               # started directly (not through run), so FFMPEG_PID is ffmpeg itself
FFMPEG_PID=$!

note "4. after ${LEAD_S}s, send the order"
sleep "$LEAD_S"
run curl -sf -X POST "http://127.0.0.1:$DASHBOARD_PORT/api/amr/orders" -H "Content-Type: application/json" -d "$ORDER_JSON"
echo

note "5. wait for the recording to end, then stop the demo"
wait "$FFMPEG_PID"
FFMPEG_PID=""
echo "video: $OUT"
