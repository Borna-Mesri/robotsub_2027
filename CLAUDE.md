# CLAUDE.md - RoboSub 2027, Graey


## What this project is
Autonomy software for **Graey**, Team Inspiration's autonomous underwater vehicle (AUV),
for the **RoboSub 2027** competition. This repository is a fork of the team's
`graey_onyx` repo (ROS 2 Humble, MIT license), which was written for the RobotX
competition. It and the team's `robosub_2026` repo are the references for this project.

The plan: trash most of it, keep a small proven core (MAVLink link, kill switch, mission base,
waypoint logic, navigation), and build everything else from scratch for RoboSub.

- RoboSub 2027: Irvine, CA, Aug 10-15, 2027. The official **2027 Team Handbook (rules, tasks,
  scoring) was not published** when this file was written. Missions are built from the
  **RoboSub 2026 Team Handbook** (2026-07-11) until it is. Do not invent task rules or point
  values, and mark every task-specific number as `TODO(handbook)`.
- Keep the MIT license and credit the original authors in the README.

## Sources
- This repo: the RobotX code, its docs in `docs/`, and `GRAEY_CONTEXT.md`.
  Those docs are historical evidence, not proof of current hardware state.
- The team's https://github.com/InspirationRobotics/robosub_2026 (ROS 1) may be used as a
  reference for RoboSub task logic and hardware (cameras, Maestro actuators, hydrophones).
  Don't copy-paste it: port ideas onto the kept ROS 2 core. Ignore other team repositories.
- robosub_2026 vision and models are ROS 1 and built for 2026 props: use them as reference only.
  Everything RoboSub-specific in this repo is new. New modules are written fresh against the kept core's
  interfaces; don't copy-adapt RobotX vision or mission code.

## Hardware (from the upstream README; VERIFY by inspecting Graey, see "Graey access")
- Jetson Orin Nano, JetPack 6.2, Ubuntu 22.04
- Flight controller: CubePilot Cube Orange running ArduSub (VECTORED_6DOF, 8 thrusters)
- Navigation sensors: Water Linked DVL A50, VectorNav VN-100, Bar30 depth
- Cameras: two Luxonis OAK-D (forward and down)
- Arduino-driven NeoPixel status strip; hardware kill switch (RC switch -> relay -> contactor)
- The upstream README says hardware commissioning was still pending. Treat every hardware
  claim as unverified until you have inspected Graey and confirmed it.

## Graey access
Graey is reachable over key-based SSH as `ssh sub` (`graey@192.168.8.105` on WiFi, or
`graey@192.168.2.2` over the tether). Direct SSH is allowed. Props, thrusters and ESC power
may be live while you work, so:
- Inspecting (logs, status, files, `systemctl status`, `docker ps`) is fine.
- Never request, store, or echo passwords, tokens, or keys. Don't `cat` files that look like secrets.
- Since 2026-12-20 the services `graey-mavproxy` and `graey-ros` run this repo
  (`~/robosub_ws/src/graey_onyx_2027`, branch `main`, ROS package `graey_onyx`) in the
  `robosub_graey` container. Rebuilding `~/robosub_ws/install` changes what runs at the next
  restart. The old RobotX stack (`~/robotx_ws`, container `graey`) is kept only for
  `deploy/switch_to_robosub.sh --rollback`; leave it alone.
- Run any test node with `ROS_DOMAIN_ID` set to something other than the live stack's, and
  point `mavlink` at an unused port, so nothing reaches the live stack or the Cube.
- Write what you learn to `docs/private/graey-findings.md` (not committed) and flag anything that
  differs from the upstream README.

## Software stack
- ROS 2 Humble, Python 3.10, `ament_python`, `colcon`
- MAVLink via `pymavlink`; **MAVProxy owns the Cube's serial port**. Nothing else may open it.
  There is no MAVROS in this codebase.
- Docker image built on `ultralytics/ultralytics:latest-jetson-jetpack6` (pin the tag!) with
  ROS 2 Humble, `depthai<3`, `pymavlink`, MAVProxy installed on top. Code is bind-mounted.

## What to KEEP (the core, and nothing more)
- `api/pixhawk/mavlink.py` (the `Link` class) and the telemetry gateway
- `api/pixhawk/kill_switch.py` (**safety-critical: keep it, do not simplify it**)
- `api/navigation/mission_base.py`, `waypoint_mission.py`, `waypoint_logic.py`, `frames.py`
- The navigation stack: `dvl_node`, `vn100_node`, `fused_nav_bridge`, estimators, supervisor
- Anything those import, directly or transitively (for example `steady_node`, `node_util`,
  `gui/navigation_view`), plus the tests for kept modules, and the launch files, params, udev
  rules, systemd units, and Dockerfile needed to run them.

## What to REMOVE (the default for everything else)
Anything not in the keep list and not required by it is deleted. That includes:
- RobotX competition comms (`api/comms/*`: OCS, competition codec/WiFi, radio missions, mesh)
- RobotX mission planning and tasks (`gui/mission_xml.py`, `competition_route.py`,
  `radio_route.py`, `route_plan.py`, `pipeline_mission.py`, the prequal missions)
- All RobotX vision and its model (`api/vision/*`, `models/*.pt`). Vision is rebuilt (Phase 4).
- The GUI, LED nodes and firmware, sonar, and recorders, unless a kept module imports them.
- Surface/GPS north-finding (`track_north`, `land_north`, `north_maneuver*`) and GPS admission and
  quality code, unless a kept module imports them. RoboSub is in a pool with no GPS.
- Most of `docs/` (dated RobotX validation notes) and RobotX-only tooling in `tools/`.

**Entangled code:** `fused_nav_bridge` is described upstream as using pressure-gated GPS
corrections, so the import graph may pull some GPS code into the keep set. If so, don't rip it
out. List it in the table with what depends on it, and I'll decide whether to untangle it.

## How to prune safely (important)
1. **Do not delete first.** Build the import graph of the files to KEEP and compute their
   transitive closure. Anything in that closure stays. Show me the keep/remove table (with the
   entangled items called out) and wait for my approval before deleting anything.
2. Do the pruning in its own branch and its own commit(s), separate from any new feature work.
3. After pruning: `colcon build`, then run the test suite for the kept modules. Report what
   still passes. Delete tests only for modules that were removed.
4. Update `setup.py` entry points, `package.xml`, launch files, and docs so nothing references
   removed code.

## Safety rules (non-negotiable)
- **Never run anything that moves the vehicle**, arms it, changes its mode, or sends setpoints.
  No `dry_run:=false`. No commands to the Cube. Mission nodes must keep `dry_run` defaulting
  to `true`.
- Do not start, stop, or restart services or containers on the Jetson unless I ask for that
  specific action.
- Preserve: sole Cube serial ownership (MAVProxy), the independent hardware kill, navigation
  health checks, and the arm/mode logic in `kill_switch`. If a change touches these, stop and
  explain the risk first.
- Treat tests that simulate hardware (SITL) as the way to validate. Real hardware tests need me
  physically present.

## Git rules
- Remote layout: `origin` is **my fork**, https://github.com/Borna-Mesri/robotsub_Graey-Onyx_2027.
  `upstream` is the team repo with pushes disabled, and `live-checkout` is the vehicle's live
  checkout (pushes disabled). Never push to the team's upstream repo. Never open pull requests or push to the team's upstream
  repo. When creating pull requests, make sure the base repository is my fork.
- Do not commit, push, or create branches unless I ask. When I do, stage **explicit paths** only.
  Never `git add -A` or `git commit -a` (I'm on macOS, which is case-insensitive; this has caused
  phantom deletions before). Check for filenames that differ only by case.
- Keep `docs/private/` out of git (it contains notes about my hardware). Make sure `.gitignore`
  lists it before you create files there.

## Phased plan
0. **Orient:** read README, `GRAEY_CONTEXT.md`, and `docs/host-setup.md`. Then inspect Graey with
   `./tools/graey_ro.sh` (start with `info`, `usb`, `docker`, `services`, `pkgs`). Write a short
   summary of what is actually on the vehicle to `docs/private/graey-findings.md` and list anything
   that differs from the upstream README. Don't start Phase 1 until I've read it.
1. **Prune plan:** produce the keep/remove table above for approval.
2. **Prune:** execute it on a branch; get the build and kept tests green.
3. **Environment:** pin the Docker base image to a specific tag; document build/run; add a
   laptop-friendly path for running unit tests without hardware.
4. **Vision, built new:** design the camera layer properly:
   - one camera driver node per OAK-D that publishes standard ROS 2 image topics
     (DepthAI v2 API, pinned), with reconnect handling
   - detectors as separate, swappable nodes that publish a typed detection message
     (class, confidence, bearing, range) in the body frame
   - offline replay from recorded bags, and unit tests on saved frames (no camera needed)
   - GPU inference on the Jetson (YOLO via the existing ultralytics setup, TensorRT export)
   - there are no RoboSub models yet: plan how to record pool footage as bags, label it, and train.
     Start from pretrained weights, and don't ship any model I haven't validated on recorded footage.
5. **RoboSub missions:** subclass `mission_base` for each task once the handbook defines them.
   Start with a gate-pass and waypoint-follow mission in `dry_run`, then SITL.

## Conventions
- Python 3.10, type hints on new code, small modules, docstrings for anything non-obvious.
- Tests use pytest; keep unit tests runnable without ROS or hardware where possible.
- Prefer clear parameters in `config/*.yaml` over constants in code.
- Don't add a dependency without telling me why.
