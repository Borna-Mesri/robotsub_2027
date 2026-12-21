#!/bin/bash
# One-time switchover of Graey's services from the RobotX stack (container `graey`,
# ~/robotx_ws) to this repo (container `robosub_graey`, ~/robosub_ws).
# Run on the Jetson from a real terminal:  sudo deploy/switch_to_robosub.sh
# Rollback: sudo deploy/switch_to_robosub.sh --rollback
set -euo pipefail
cd "$(dirname "$0")"
BACKUP=/etc/systemd/system/graey-robotx-backup
UNITS="graey-mavproxy.service graey-ros.service"

if [ "${1:-}" = "--rollback" ]; then
  systemctl stop graey-ros graey-mavproxy
  cp -a "$BACKUP"/. /etc/systemd/system/
  systemctl daemon-reload
  systemctl enable graey-sonar-launcher
  docker update --restart unless-stopped graey && docker start graey
  systemctl start graey-mavproxy graey-ros graey-sonar-launcher
  systemctl is-active graey-mavproxy graey-ros
  exit 0
fi

docker inspect robosub_graey >/dev/null   # fail early if the new container is missing
test -f /home/graey/robosub_ws/install/setup.bash || { echo "build the workspace first (colcon build in robosub_graey)"; exit 1; }

# 1. keep the RobotX units and overrides for rollback
mkdir -p "$BACKUP"
for u in $UNITS graey-sonar-launcher.service; do
  [ -e /etc/systemd/system/$u ] && cp -a /etc/systemd/system/$u "$BACKUP"/
  [ -d /etc/systemd/system/$u.d ] && cp -a /etc/systemd/system/$u.d "$BACKUP"/
done

# 2. stop the RobotX stack (releases the Cube serial port)
systemctl stop graey-ros graey-mavproxy graey-sonar-launcher || true
systemctl disable graey-sonar-launcher || true

# 3. install the new units; the old drop-ins would override ExecStart, so remove them
for u in $UNITS; do rm -rf /etc/systemd/system/$u.d; cp systemd/$u /etc/systemd/system/; done
cp logrotate/graey /etc/logrotate.d/graey
mkdir -p /home/graey/robosub_ws/logs && chown graey:graey /home/graey/robosub_ws/logs

# 4. old container idle and off at boot; new stack on
docker update --restart no graey && docker stop graey
systemctl daemon-reload
systemctl enable graey-mavproxy graey-ros
systemctl start graey-mavproxy graey-ros
sleep 20
systemctl is-active graey-mavproxy graey-ros
tail -n 20 /home/graey/robosub_ws/logs/graey-ros.log
