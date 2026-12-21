#!/bin/bash
# Create the robosub_<vehicle> container: scripts/run_container.sh [graey|onyx]
# Environment = image, code = bind-mounted from ~/robosub_ws on the host.
# Runtime flags are NOT in the image; they must be passed here.
# No restart policy: it must not start MAVProxy or nodes while another stack owns the Cube.
set -euo pipefail
VEHICLE=${1:-graey}
docker run -dit --name "robosub_$VEHICLE" \
  --runtime nvidia \
  --privileged \
  --net=host \
  -e ROBOSUB_VEHICLE="$VEHICLE" \
  -v /dev:/dev \
  -v "$HOME/robosub_ws:/root/robosub_ws" \
  "robosub:$VEHICLE"
