# Graey AUV: RoboSub 2027

Autonomy software for **Graey**, Team Inspiration's autonomous underwater vehicle,
for **RoboSub 2027** (Irvine, CA, Aug 10-15, 2027). ROS 2 Humble, Python 3.10.

This is a pruned fork of the team's
[`robotx_graey_2026`](https://github.com/InspirationRobotics/robotx_graey_2026)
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
| Navigation | `dvl_node` (DVL A50), `vn100_node` (VN-100), `fused_nav_bridge` → Cube EKF, estimators, `navigation_supervisor` |
| Missions | `mission_base` (state machine, RC start/abort, pilot takeover), `waypoint_mission` (RoboSub, no GPS), `waypoint_plan` (pure validation) |
| Simulation | `sitl_sensor_sim`, `sitl_mission`, `launch/sitl.launch.py`, `sitl/`, `sim/` |

**Still GPS-entangled (untangle later):** `bridge_estimator`, `relative_estimator` and
`fused_nav_bridge` import `gps_admission`, `gps_quality`, `land_north`, `track_north`,
`north_alignment` and `geographic_frame`. `waypoint_logic` (the RobotX GPS waypoint run)
and `mission_reference` are kept with their tests but are not used by the RoboSub mission.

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

## Running

```bash
# inside the container, after MAVProxy is up
colcon build && source install/setup.bash
ros2 launch robotx_graey_2026 core.launch.py                 # kill switch, sensors, navigation
ros2 launch robotx_graey_2026 core.launch.py waypoint_mission_enabled:=true   # + mission (dry run)
```

The waypoint mission waits for the RC start button (`rc_start`), takes its legs from
`config/graey_params.yaml` (`waypoint_mission.waypoints`, flat `[forward, right, depth, ...]`
in metres relative to the start pose), and **defaults to `dry_run:=true`**: it prints the
plan and never arms, changes mode or sends setpoints. Pass `dry_run:=false` only in the
water, with a person at the kill switch.

Test without hardware:

```bash
python3 -m pytest test                       # unit tests, no vehicle needed
ros2 launch robotx_graey_2026 sitl.launch.py # navigation stack against synthetic sensors
```

## Credits and license

MIT licensed (see [LICENSE](LICENSE)). Based on `robotx_graey_2026` by Team Inspiration's
RobotX 2026 software team, including Beichen530, Ruth Tu, Chris, Chase, Vakamudi and
1npk412 (from the upstream git history).
