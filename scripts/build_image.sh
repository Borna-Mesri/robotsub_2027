#!/bin/bash
# Build the robosub image for one vehicle: scripts/build_image.sh [graey|onyx]
# The base image (JetPack-specific) is read from config/<vehicle>/base_image.
set -euo pipefail
VEHICLE=${1:-graey}
REPO=$(cd "$(dirname "$0")/.." && pwd)
BASE=$(cat "$REPO/config/$VEHICLE/base_image")
docker build --build-arg BASE_IMAGE="$BASE" -t "robosub:$VEHICLE" "$REPO/docker"
