#!/usr/bin/env python3
"""Slim RoboSub waypoint mission, built on mission_base.

Flight: WAIT_NAV -> ARM -> DIVE -> TO_GATE -> TO_MARKER (walk every waypoint)
-> RETURN_HOME -> SURFACE -> DONE.

- Waypoints are (forward, right, depth) offsets from the pose captured at mission
  start (see waypoint_plan.py). There is no GPS, no radio and no GUI.
- TO_GATE uses mission_base's ``gate_forward`` parameter. For a plain waypoint run
  set ``gate_forward`` equal to your first leg, or to 0.0 to skip it.
  TODO(handbook): gate distance and depth come from the 2027 handbook.
- All of mission_base's safety behaviour applies unchanged: RC start/abort, pilot
  takeover on any mode change away from GUIDED, the optional navigation-supervisor
  gate, per-state timeouts, and disarm + MANUAL on completion.

SAFETY: dry_run defaults to True (inherited from mission_base). In dry run the node
prints the plan and its state transitions and never arms, changes mode or sends
setpoints. Set dry_run:=false only in the water, with a person at the kill switch.
"""
from robotx_graey_2026.api.navigation.mission_base import MissionBase, S
from robotx_graey_2026.api.navigation.waypoint_plan import (
    DEFAULT_MAX_DEPTH_M, DEFAULT_MAX_RANGE_M, DEFAULT_MIN_DEPTH_M, describe, parse_waypoints)
from robotx_graey_2026.api.node_util import run


class WaypointMission(MissionBase):
    def __init__(self):
        super().__init__('waypoint_mission')

    # ---------- mission_base hooks ----------
    def declare_extra_parameters(self):
        p = self.declare_parameter
        p('waypoints', [0.0])                   # flat [f, r, d, ...]; [0.0] stands for "empty"
        p('min_depth_m', DEFAULT_MIN_DEPTH_M)
        p('max_depth_m', DEFAULT_MAX_DEPTH_M)
        p('max_range_m', DEFAULT_MAX_RANGE_M)

    def read_extra_parameters(self):
        g = self.get_parameter
        flat = list(g('waypoints').value)
        if flat == [0.0]:                       # ROS 2 cannot declare an empty double array
            flat = []
        self.plan = parse_waypoints(flat, g('min_depth_m').value,
                                    g('max_depth_m').value, g('max_range_m').value)
        self.get_logger().info(f'RoboSub waypoint plan ({len(self.plan)} legs):\n{describe(self.plan)}')
        if not self.plan:
            self.get_logger().warn('No waypoints given: the mission will dive, return home and surface')

    def do_to_marker(self):
        """Walk the waypoint list. self.step is mission_base's per-mission index."""
        if self.step >= len(self.plan):
            self.enter(S.RETURN_HOME)
            return
        forward, right, depth = self.plan[self.step]
        self.goto(forward, right, depth, f'waypoint {self.step + 1}/{len(self.plan)}')
        if self.reached():
            self.get_logger().info(f'reached waypoint {self.step + 1}')
            self.step += 1
            self.state_t0 = self.now()          # each leg gets its own state_timeout

    def do_maneuver(self):
        """Not used by this mission; TO_MARKER hands straight to RETURN_HOME."""
        self.enter(S.RETURN_HOME)


def main():
    run(WaypointMission, ownership='waypoint_mission')


if __name__ == '__main__':
    main()
