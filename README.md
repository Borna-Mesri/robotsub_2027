# Graey AUV: RoboSub 2027

Autonomy software for **Graey**, Team Inspiration's autonomous underwater vehicle,
for **RoboSub 2027** (Irvine, CA, Aug 10-15, 2027). ROS 2 Humble, Python 3.10.

This is a pruned fork of the team's
[`graey_onyx`](https://github.com/InspirationRobotics/graey_onyx)
(RobotX 2026). Only a small, proven core was kept; everything RoboSub-specific is
being built new. Project rules and the phased plan are in [CLAUDE.md](CLAUDE.md).

> The 2027 Team Handbook was not published when this was written. Task rules and
> point values are not encoded anywhere. Every task-specific number is marked
> `TODO(handbook)`.

## What is here

| Area | Modules |
|---|---|
| MAVLink | `api/pixhawk/mavlink.py` (`Link`), `telemetry_gateway`, `gateway_core`, `ros_link`, `identity` |
| Safety | `api/pixhawk/kill_switch.py` (RC kill / arm / mode; commands the hardware kill relay) |
| Navigation | `dvl_node` (DVL A50), `vn100_node` (VN-100), `dvl_bridge` (DVL + VN-100 + depth → Cube EKF as ODOMETRY, no GPS) |
| Missions | `mission_base` (state machine, RC start/abort, pilot takeover), `robosub_mission` + `robosub_plan` (2026 handbook run), `waypoint_mission` + `waypoint_plan` (pool test) |
| Simulation | `sitl_sensor_sim`, `sitl_mission`, `launch/sitl.launch.py`, `sitl/`, `sim/` |

**Navigation (`dvl_bridge`):** dead-reckons position from DVL velocity rotated by the VN-100
attitude, takes depth from the Cube's Bar30 (zeroed from the first disarmed readings, so start
the stack at the surface), and sends one MAVLink ODOMETRY at 20 Hz. It sends nothing until
launched with `odometry_enabled:=true` (after DVL commissioning). If the DVL drops out it coasts
for `dvl_coast_s` (2 s), then stops so the Cube's EKF fails over. Status: `/graey/navigation/status`.
The Cube EKF3 settings it expects are `CUBE_PROFILE` in `dvl_bridge.py`. It replaced the
RobotX GPS/north-alignment bridge and its estimators (about 2,000 lines).

Removed from RobotX: competition comms, radio, GUI and laptop GCS, LEDs and LED
firmware, sonar, all vision and YOLO models, RobotX/prequal missions and routes,
north-finding manoeuvres, and dated validation notes. Vision is rebuilt in Phase 4.

## Hardware (from upstream; verify on the vehicle)

- Jetson Orin Nano (JetPack 6.2, Ubuntu 22.04). Code runs in the `graey` Docker container.
- CubePilot Cube Orange running ArduSub, VECTORED_6DOF, 8 thrusters.
  **MAVProxy owns the Cube's serial port; nothing else may open it.**
- Water Linked DVL A50, VectorNav VN-100, Bar30 depth.
- Two Luxonis OAK-D cameras (forward, down). Not used by any node yet.
- Hardware kill: RC switch → Pololu RC switch → solid-state relay → 120 A contactor
  feeding the ESCs, plus an in-series reed switch. `kill_switch` also disarms the Cube
  and forces MANUAL.

## Docker and vehicles

Each vehicle has a folder in `config/`: `base_image` (the pinned, JetPack-specific Docker
base) and `params.yaml` (node parameters). Graey is set up; Onyx (older JetPack) gets
`config/onyx/` when its turn comes.

```bash
scripts/build_image.sh graey     # image robosub:graey
scripts/run_container.sh graey   # container robosub_graey, ~/robosub_ws -> /root/robosub_ws
```

## Running

```bash
# inside the container, after MAVProxy is up (ROBOSUB_VEHICLE picks config/<vehicle>/)
colcon build && source install/setup.bash
ros2 launch graey_onyx core.launch.py                 # kill switch, sensors, navigation
ros2 launch graey_onyx core.launch.py waypoint_mission_enabled:=true   # + pool waypoint test (dry run)
ros2 launch graey_onyx core.launch.py robosub_mission_enabled:=true    # + competition run (dry run)
# Missions wait for navigation_ready from dvl_bridge. On land (no DVL) add navigation_supervised:=false.
```

The competition run (`robosub_mission`, settings in `config/graey/params.yaml`) follows the
RoboSub 2026 handbook: coin-flip start (`gate_heading_deg`), gate pass on the role's side
(`role_side`), style yaw quarter turns, then back through the gate (Return Home). Slalom,
bins, torpedoes and octagon are listed in `tasks` but skipped until vision, hydrophones and
actuators exist.

The waypoint mission waits for the RC start button (`rc_start`), takes its legs from
`config/graey/params.yaml` (`waypoint_mission.waypoints`, flat `[forward, right, depth, ...]`
in metres relative to the start pose), and **defaults to `dry_run:=true`**: it prints the
plan and never arms, changes mode or sends setpoints. Pass `dry_run:=false` only in the
water, with a person at the kill switch.

Test without hardware:

```bash
python3 -m pytest test                       # unit tests, in the container
PYTHONPATH=. python3 test/test_robosub_plan.py   # pure mission tests, any laptop (no ROS)
ros2 launch graey_onyx sitl.launch.py # navigation stack against synthetic sensors
```

## Credits and license

MIT licensed (see [LICENSE](LICENSE)). Based on `graey_onyx` by Team Inspiration's
RobotX 2026 software team, including Beichen530, Ruth Tu, Chris, Chase, Vakamudi and
1npk412 (from the upstream git history).
