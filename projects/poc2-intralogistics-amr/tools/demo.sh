#!/usr/bin/env bash
# POC2 one-command demo: `make demo` (ship-plan step 9). Written 2026-11-29 from README-ship-draft.md.
#
# What it starts, in order:
#   1. colcon build of ros2_ws in the amr container
#   2. X11 access for the container (skipped when HEADLESS=true)
#   3. the MQTT broker (left alone if it is already running; stopped on exit only if this script started it)
#   4. ONE detached amr container running: Gazebo sim -> EKF + AMCL on the saved map -> Nav2 -> VDA 5050 bridge
#   5. the FastAPI dashboard on the PC, in the foreground (Ctrl-C ends the demo and cleans up)
#
# Isolation: every ROS and Gazebo command gets ROS_DOMAIN_ID and GZ_PARTITION from the variables below.
#   ROS 2 docs: "ROS 2 nodes on the same domain can freely discover and send messages to each other, while
#   ROS 2 nodes on different domains cannot." and "simply choose a domain ID between 0 and 101, inclusive."
#   (https://github.com/ros2/ros2_documentation/blob/jazzy/source/Concepts/Intermediate/About-Domain-ID.rst)
#   Gazebo Transport docs: GZ_PARTITION "Specifies a partition name for all the nodes declared inside this
#   process." (https://gazebosim.org/api/transport/13/envvars.html)
# The defaults (42, poc2-demo) are the Makefile's one shared default for every ROS target (sim, slam,
# localize, test, demo), so a demo WOULD talk to a `make sim` left running with the same values. The preflight
# therefore also refuses to start while any other amr container of the compose stack runs.
# ONE demo at a time: all demos share the broker and the same VDA 5050 MQTT topics (mqtt_topics.json), so a
# second demo would take the first one's orders. The preflight refuses to start while any poc2-stack-* runs.
#
# Usage: tools/demo.sh [--dry-run] [--help]
#   ROS_DOMAIN_ID=43 GZ_PARTITION=poc2-b tools/demo.sh     # other IDs, e.g. if 42 is used by another tool
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"          # projects/poc2-intralogistics-amr
SHARED="$(cd "$HERE/../poc-shared" && pwd)"
ROS_DOMAIN_ID="${ROS_DOMAIN_ID:-42}"
GZ_PARTITION="${GZ_PARTITION:-poc2-demo}"
COMPOSE_PROJECT="${COMPOSE_PROJECT:-robo-poc}"   # the name in docker-compose.yml; the broker is shared by name
HEADLESS="${HEADLESS:-false}"                     # true: no Gazebo window, no xhost
DASHBOARD_PORT="${DASHBOARD_PORT:-8000}"
IMAGE="robo-poc2-amr:jazzy"
STACK_NAME="poc2-stack-${GZ_PARTITION}"
SIM_WAIT_S="${SIM_WAIT_S:-20}"                     # seconds for Gazebo to publish /scan before localization starts
NODE_WAIT_S="${NODE_WAIT_S:-10}"                   # seconds between the later launches
DRY_RUN=0
# Python for the dashboard: the venv from poc-shared/dashboard/requirements.txt if it exists (Ubuntu's own python3
# has no fastapi), else python3. PYTHONPATH is cleared when it runs: a sourced ROS setup leaks its packages into it.
DASHBOARD_VENV_PY="$HOME/.venvs/poc2-dashboard/bin/python"
if [[ -x "$DASHBOARD_VENV_PY" ]]; then DEFAULT_PY="$DASHBOARD_VENV_PY"; else DEFAULT_PY=python3; fi
DASHBOARD_PYTHON="${DASHBOARD_PYTHON:-$DEFAULT_PY}"

usage() { sed -n '2,22p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; }

for arg in "$@"; do
  case "$arg" in
    --dry-run) DRY_RUN=1 ;;
    -h|--help) usage; exit 0 ;;
    *) echo "unknown argument: $arg (try --help)" >&2; exit 2 ;;
  esac
done

if ! [[ "$ROS_DOMAIN_ID" =~ ^[0-9]+$ ]] || (( ROS_DOMAIN_ID > 101 )); then
  echo "ROS_DOMAIN_ID must be a whole number from 0 to 101 (ROS 2 docs), got '$ROS_DOMAIN_ID'" >&2
  exit 2
fi
if ! [[ "$GZ_PARTITION" =~ ^[A-Za-z0-9_-]+$ ]]; then
  echo "GZ_PARTITION must be letters, digits, '-' or '_' (it is also used in a container name), got '$GZ_PARTITION'" >&2
  exit 2
fi

COMPOSE=(docker compose -p "$COMPOSE_PROJECT" -f "$SHARED/docker-compose.yml")
ISOLATE=(-e "ROS_DOMAIN_ID=$ROS_DOMAIN_ID" -e "GZ_PARTITION=$GZ_PARTITION")
DEMO_LOCK="${POC2_DEMO_LOCK:-${XDG_RUNTIME_DIR:-/tmp}/poc2-demo.lock}"  # shared by every demo on this PC
ROS_ENV="export ROS_DOMAIN_ID=$ROS_DOMAIN_ID GZ_PARTITION=$GZ_PARTITION && source /opt/ros/jazzy/setup.bash"

# Print each command (shell-quoted) before running it; in --dry-run only print.
run() {
  printf '+'; printf ' %q' "$@"; printf '\n'
  if (( DRY_RUN == 0 )); then "$@"; fi
}
note() { echo "# $*"; }

BUILD_CMD="cd /ros2_ws && $ROS_ENV && colcon build --symlink-install"
STACK_CMD="cd /ros2_ws && $ROS_ENV && source install/setup.bash \
&& (ros2 launch amr_bringup sim.launch.py headless:=$HEADLESS &) && sleep $SIM_WAIT_S \
&& (ros2 launch amr_bringup localize.launch.py &) && sleep $NODE_WAIT_S \
&& (ros2 launch amr_bringup nav.launch.py &) && sleep $NODE_WAIT_S \
&& exec ros2 run amr_vda5050 vda_bridge"

preflight() {
  local problems=0
  command -v docker >/dev/null || { echo "missing: docker" >&2; problems=1; }
  docker image inspect "$IMAGE" >/dev/null 2>&1 || { echo "missing: image $IMAGE (run make build)" >&2; problems=1; }
  local running
  running="$(docker ps --format '{{.Names}}' | grep '^poc2-stack-' || true)"
  if [[ -n "$running" ]]; then
    echo "a demo is already running ($running); demos share the MQTT topics, so only one runs at a time" >&2
    problems=1
  fi
  local amr_running
  amr_running="$(docker ps --filter "label=com.docker.compose.service=amr" --format '{{.Names}}' || true)"
  if [[ -n "$amr_running" ]]; then
    echo "an amr container is already running ($amr_running), e.g. make sim; with the shared IDs it would join the demo's ROS network, so stop it first" >&2
    problems=1
  fi
  if curl -s -o /dev/null "http://127.0.0.1:$DASHBOARD_PORT/" 2>/dev/null; then
    echo "port $DASHBOARD_PORT already answers (another dashboard?); stop it or set DASHBOARD_PORT" >&2
    problems=1
  fi
  docker run --rm --network none "$IMAGE" python3 -c "import paho.mqtt" 2>/dev/null \
    || { echo "blocked: $IMAGE has no python3-paho-mqtt, so vda_bridge cannot start (night report, step 6)" >&2; problems=1; }
  env -u PYTHONPATH "$DASHBOARD_PYTHON" -c "import fastapi, uvicorn, paho.mqtt" 2>/dev/null \
    || { echo "blocked: $DASHBOARD_PYTHON lacks fastapi, uvicorn or paho-mqtt for the dashboard; make one with: python3 -m venv ~/.venvs/poc2-dashboard && ~/.venvs/poc2-dashboard/bin/pip install -r ../poc-shared/dashboard/requirements.txt" >&2; problems=1; }
  # The bridge reads MQTT_HOST before mqtt_topics.json (amr_vda5050/config.py:broker_address); the file's
  # 127.0.0.1 would be the container itself, so compose must keep MQTT_HOST=broker for the amr service.
  if ! grep -q 'MQTT_HOST=broker' "$SHARED/docker-compose.yml"; then
    echo "blocked: docker-compose.yml no longer sets MQTT_HOST=broker for amr, so the bridge would look for the broker inside its own container" >&2
    problems=1
  fi
  return "$problems"
}

STARTED_BROKER=0
cleanup() {
  note "cleanup"
  if (( DRY_RUN == 1 )) || docker ps -a --format '{{.Names}}' | grep -qx "$STACK_NAME"; then
    run docker stop "$STACK_NAME" || true
  fi
  if (( STARTED_BROKER == 1 )); then
    run "${COMPOSE[@]}" stop broker || true
  else
    note "broker left running: this script did not start it"
  fi
  if [[ "$HEADLESS" != "true" ]]; then run xhost -local:docker || true; fi
}

note "POC2 demo: ROS_DOMAIN_ID=$ROS_DOMAIN_ID GZ_PARTITION=$GZ_PARTITION compose project=$COMPOSE_PROJECT headless=$HEADLESS"
if (( DRY_RUN == 1 )); then
  note "dry run: commands are printed, nothing is started"
  note "real runs first check: docker, image $IMAGE, no running $STACK_NAME or other amr container, paho-mqtt in the image, fastapi+uvicorn+paho on the PC, MQTT_HOST=broker in compose"
else
  # One lock for every partition, held until this script exits: demos share the MQTT topics, and two runs
  # that pass preflight at the same moment would both start (CodeRabbit, 2026-11-29).
  exec 9>"$DEMO_LOCK"
  flock -n 9 || { echo "another demo is starting or running (lock $DEMO_LOCK); only one runs at a time" >&2; exit 1; }
  preflight || { echo "demo not started: fix the lines above" >&2; exit 1; }
fi

note "1. build the ROS workspace"
run "${COMPOSE[@]}" run --rm "${ISOLATE[@]}" amr bash -c "$BUILD_CMD"

if [[ "$HEADLESS" != "true" ]]; then
  note "2. let the container draw on this screen"
  run xhost +local:docker
fi
trap cleanup EXIT

note "3. MQTT broker (start only if it is not already up)"
if (( DRY_RUN == 1 )) || ! "${COMPOSE[@]}" ps --status running --services 2>/dev/null | grep -qx broker; then
  run "${COMPOSE[@]}" up -d broker
  STARTED_BROKER=1
fi

note "4. sim, localization, Nav2 and the VDA 5050 bridge in one container ($STACK_NAME)"
run "${COMPOSE[@]}" run -d --rm --name "$STACK_NAME" "${ISOLATE[@]}" -e "POC_SHARED_DIR=/" amr bash -c "$STACK_CMD"

note "5. dashboard on http://127.0.0.1:$DASHBOARD_PORT (Ctrl-C to stop the demo)"
cd "$SHARED"
run env -u PYTHONPATH "$DASHBOARD_PYTHON" -m uvicorn dashboard.app:app --host 127.0.0.1 --port "$DASHBOARD_PORT"
