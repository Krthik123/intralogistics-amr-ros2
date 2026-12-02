#!/usr/bin/env bash
# Download the free Gazebo Fuel models the plant world uses (about 150 MB) into
# ros2_ws/src/amr_bringup/models/fuel/ (git-ignored). Chosen for looks (Karthik, 2026-12-02: personal portfolio, best
# available, licence not a filter); credits are in models/fuel/CREDITS.md, written by this script.
# Source: https://fuel.gazebosim.org (REST: /1.0/<owner>/models/<name>.zip). Run from any folder.
set -euo pipefail
here="$(cd "$(dirname "$0")/.." && pwd)"
dest="$here/ros2_ws/src/amr_bringup/models/fuel"
mkdir -p "$dest"
MODELS=(
  "OpenRobotics|Forklift|CC-BY-4.0"
  "OpenRobotics|Pallet_Rack|CC-BY-4.0"
  "OpenRobotics|Pallet_Standard|CC-BY-4.0"
  "OpenRobotics|Euro pallet|CC0-1.0"
  "OpenRobotics|Pallet_Jack|CC-BY-4.0"
  "OpenRobotics|Packing_Station|CC-BY-4.0"
  "OpenRobotics|Hand_Cart|CC-BY-4.0"
  "Open-RMF|conveyor_block|CC-BY-4.0"
  "OpenRobotics|Depot|CC-BY-4.0"
  "OpenRobotics|actor - relative paths|CC-BY-4.0"
)
echo "# Credits: Gazebo Fuel models used by worlds/plant.sdf" > "$dest/CREDITS.md"
for entry in "${MODELS[@]}"; do
  IFS='|' read -r owner name licence <<< "$entry"
  folder="$dest/$(echo "$name" | tr ' ' '_' | tr -d '-' | tr -s '_')"
  url="https://fuel.gazebosim.org/1.0/$owner/models/$(echo "$name" | sed 's/ /%20/g').zip"
  if [ ! -f "$folder/model.sdf" ]; then
    tmp="$(mktemp -d)"
    curl -sSfL --max-time 120 -o "$tmp/m.zip" "$url"
    mkdir -p "$folder" && unzip -q -o "$tmp/m.zip" -d "$folder" && rm -rf "$tmp"
  fi
  echo "- $owner/$name ($licence): $url" >> "$dest/CREDITS.md"
  echo "ok  $(du -sh "$folder" | cut -f1)  $folder"
done
