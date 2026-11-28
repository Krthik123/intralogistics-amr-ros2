#!/usr/bin/env bash
# Record the POC2 demo video (ship-plan step 9: a 3-4 minute video). Written 2026-11-29. NOT RUN YET.
#
# Order:
#   1. start tools/demo.sh in the background (it sets ROS_DOMAIN_ID and GZ_PARTITION for every sim command)
#   2. wait until the dashboard answers on /api/status
#   3. start the screen recording (ffmpeg x11grab)
#   4. after LEAD_S seconds, send one VDA 5050 order from the dashboard: machine pick-up -> drop-off,
#      with the stations read from amr_mission/config/mission.yaml
#   5. stop when the recording ends (VIDEO_S seconds), then stop the demo (its cleanup runs)
#
# ffmpeg manual (man ffmpeg-devices, x11grab): "X11 video input device." ... "This device allows one to capture
# a region of an X11 display." Example: "ffmpeg -f x11grab -framerate 25 -video_size cif -i :0.0 out.mpg".
# Caution: this PC's desktop is a Wayland session; x11grab sees only X11 (XWayland) windows, so the Gazebo
# window (X11 from Docker) should appear but the browser may record black. Untested. Fallback: GNOME's own
# screen recorder (Ctrl+Shift+Alt+R) while running tools/demo.sh by hand.
#
# Usage: tools/record_demo_video.sh [--dry-run] [--help]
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
MISSION="$HERE/ros2_ws/src/amr_mission/config/mission.yaml"
DRY_RUN=0

for arg in "$@"; do
  case "$arg" in
    --dry-run) DRY_RUN=1 ;;
    -h|--help) sed -n '2,19p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "unknown argument: $arg (try --help)" >&2; exit 2 ;;
  esac
done

run() {
  printf '+'; printf ' %q' "$@"; printf '\n'
  if (( DRY_RUN == 0 )); then "$@"; fi
}
note() { echo "# $*"; }

# The order body: pick_up then drop_off from mission.yaml (map frame, metres and radians).
ORDER_JSON="$(python3 - "$MISSION" <<'EOF'
import json, sys, yaml
stations = yaml.safe_load(open(sys.argv[1], encoding="utf-8"))["stations"]
print(json.dumps({"stations": [
    {"x": stations[name]["x"], "y": stations[name]["y"], "theta": stations[name]["yaw"]}
    for name in ("pick_up", "drop_off")
]}))
EOF
)"

note "recording: ROS_DOMAIN_ID=$ROS_DOMAIN_ID GZ_PARTITION=$GZ_PARTITION ${VIDEO_S}s at ${VIDEO_SIZE}@${FRAMERATE} to $OUT"
if (( DRY_RUN == 1 )); then
  note "dry run: commands are printed, nothing is started. The demo's own sequence follows."
  note "1. start the demo in the background; its own commands, from tools/demo.sh --dry-run:"
  printf '+ bash %q &\n' "$HERE/tools/demo.sh"
  bash "$HERE/tools/demo.sh" --dry-run | sed 's/^/    /'
  note "2. wait for the dashboard (up to ${READY_TIMEOUT_S}s)"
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
mkdir -p "$(dirname "$OUT")"

note "1. start the demo in the background"
set -m                       # job control: the demo gets its own process group, so Ctrl-C reaches uvicorn too
bash "$HERE/tools/demo.sh" &
DEMO_PID=$!
set +m
trap 'kill -INT -- "-$DEMO_PID" 2>/dev/null || true; wait "$DEMO_PID" 2>/dev/null || true' EXIT

note "2. wait for the dashboard (up to ${READY_TIMEOUT_S}s)"
deadline=$(( SECONDS + READY_TIMEOUT_S ))
until curl -sf "http://127.0.0.1:$DASHBOARD_PORT/api/status" >/dev/null; do
  kill -0 "$DEMO_PID" 2>/dev/null || { echo "the demo stopped before the dashboard came up" >&2; exit 1; }
  (( SECONDS < deadline )) || { echo "dashboard not up after ${READY_TIMEOUT_S}s" >&2; exit 1; }
  sleep 2
done

note "3. record the screen"
run ffmpeg -y -f x11grab -video_size "$VIDEO_SIZE" -framerate "$FRAMERATE" -i "$GRAB_DISPLAY" -t "$VIDEO_S" \
  -c:v libx264 -preset veryfast -pix_fmt yuv420p "$OUT" &
FFMPEG_PID=$!

note "4. after ${LEAD_S}s, send the order"
sleep "$LEAD_S"
run curl -sf -X POST "http://127.0.0.1:$DASHBOARD_PORT/api/amr/orders" -H "Content-Type: application/json" -d "$ORDER_JSON"
echo

note "5. wait for the recording to end, then stop the demo"
wait "$FFMPEG_PID"
echo "video: $OUT"
