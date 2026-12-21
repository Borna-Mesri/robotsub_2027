#!/usr/bin/env python3
"""RoboSub competition run (2026 handbook tasks), built on mission_base.

What runs today, with no vision, hydrophones or actuators:
- Coin flip: set gate_heading_deg to the measured compass heading of the gate, and the
  mission frame uses it whatever way the sub was placed (HEADS sideways, TAILS backwards).
- Gate: pass through the half showing our role (role_side), at mission depth.
- Style: yaw quarter turns in the gate plane, always the same way.
- Return home: back through the same gate half underwater, then home and surface.
Every other task in `tasks` is logged and skipped until its vision/actuator exists.

SAFETY: dry_run defaults to True (mission_base). Set dry_run:=false only in the water
with a person at the kill switch.
"""
import math

from robotx_graey_2026.api.navigation import robosub_plan as plan
from robotx_graey_2026.api.navigation.mission_base import MissionBase, S
from robotx_graey_2026.api.node_util import run


class RobosubMission(MissionBase):
    def __init__(self):
        super().__init__('robosub_mission')

    def declare_extra_parameters(self):
        p = self.declare_parameter
        p('role', 'survey_repair')              # TODO(handbook): 2027 roles
        p('role_side', 'left')                  # which gate half shows our role; set on site
        p('gate_heading_deg', -1.0)             # compass heading through the gate; <0 = start heading
        p('style_quarter_turns', 4)
        p('style_direction', 1)                 # 1 clockwise, -1 counter-clockwise
        p('past_gate_m', 1.0)                   # clear the gate before turning to other tasks
        p('yaw_thresh_deg', 10.0)
        p('tasks', ['gate', 'style', 'return_home'])

    def read_extra_parameters(self):
        g = self.get_parameter
        if g('role').value not in plan.ROLES:
            raise ValueError(f'role must be one of {plan.ROLES}')
        self.tasks = plan.validate_tasks(g('tasks').value)
        self.gate_r = plan.gate_right_offset(g('role_side').value)
        self.gate_heading = g('gate_heading_deg').value
        self.turns = g('style_quarter_turns').value if 'style' in self.tasks else 0
        self.turn_dir = g('style_direction').value
        plan.style_yaws(0.0, self.turns, self.turn_dir)          # validate now, not mid-run
        self.past_gate = g('past_gate_m').value
        self.yaw_thresh = math.radians(g('yaw_thresh_deg').value)
        self.yaws = []
        self.cleared_gate = False
        self.get_logger().info(
            f'RoboSub run: role={g("role").value} side={g("role_side").value} '
            f'gate_right={self.gate_r:+.2f} m\n{plan.describe(self.tasks)}')

    def enter(self, s):
        # Coin flip: the gate heading, not the way the sub was placed, defines "forward".
        if s == S.ARM and self.gate_heading >= 0:
            self.start_yaw = math.radians(self.gate_heading)
            self.get_logger().info(f'mission frame set to gate heading {self.gate_heading:.0f} deg')
        if s == S.TO_MARKER:
            self.yaws = plan.style_yaws(self.start_yaw, self.turns, self.turn_dir)
            self.step = 0
        super().enter(s)

    def yaw_reached(self, target):
        if self.dry:
            return self.reached()
        return (self.reached() and self.cur_yaw is not None
                and abs(plan.wrap(self.cur_yaw - target)) < self.yaw_thresh)

    def do_to_marker(self):
        """Style spins in the gate plane, then clear the gate."""
        n, e = self.fr_to_ned(self.gate_f, self.gate_r)
        if self.step < len(self.yaws):
            target = self.yaws[self.step]
            self.goto_ned(n, e, self.depth, target, f'style turn {self.step + 1}/{len(self.yaws)}')
            if self.yaw_reached(target):
                self.step += 1
                self.state_t0 = self.now()      # each turn gets its own state_timeout
            return
        self.goto(self.gate_f + self.past_gate, self.gate_r, self.depth, 'clear the gate')
        if self.reached():
            self.enter(S.MANEUVER)

    def do_maneuver(self):
        """Tasks between the gate and return home. None run yet: each needs vision or an actuator."""
        for t in self.tasks[1:]:
            if t not in plan.IMPLEMENTED:
                self.get_logger().warn(f'skipping {plan.TASKS[t]["name"]}: needs {", ".join(plan.TASKS[t]["needs"])}')
        self.enter(S.RETURN_GATE if 'return_home' in self.tasks else S.SURFACE)


def main():
    run(RobosubMission, ownership='robosub_mission')


if __name__ == '__main__':
    main()
