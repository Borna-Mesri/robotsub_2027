"""RoboSub waypoint plan validation and mission safety defaults. No ROS needed."""
import ast
import math
from pathlib import Path
import unittest

from robotx_graey_2026.api.navigation.waypoint_plan import describe, parse_waypoints

ROOT = Path(__file__).parents[1]


class ParseWaypointsTests(unittest.TestCase):
    def test_flat_array_becomes_legs(self):
        self.assertEqual(parse_waypoints([4, 0, 1.0, 8, 2, 1.5]),
                         [(4.0, 0.0, 1.0), (8.0, 2.0, 1.5)])

    def test_empty_plan_is_allowed(self):
        self.assertEqual(parse_waypoints([]), [])
        self.assertIn('no waypoints', describe([]))

    def test_rejects_incomplete_groups(self):
        with self.assertRaises(ValueError):
            parse_waypoints([1.0, 2.0])

    def test_rejects_non_finite_and_bool(self):
        for bad in ([math.nan, 0, 1], [0, math.inf, 1], [True, 0, 1]):
            with self.assertRaises(ValueError):
                parse_waypoints(bad)

    def test_depth_limits(self):
        with self.assertRaises(ValueError):
            parse_waypoints([1, 0, 0.1])            # too shallow
        with self.assertRaises(ValueError):
            parse_waypoints([1, 0, 10.0])           # too deep
        self.assertEqual(parse_waypoints([1, 0, 4.0], max_depth=5.0), [(1.0, 0.0, 4.0)])

    def test_range_limit(self):
        with self.assertRaises(ValueError):
            parse_waypoints([30, 30, 1.0])

    def test_bad_limits_rejected(self):
        with self.assertRaises(ValueError):
            parse_waypoints([1, 0, 1], min_depth=2.0, max_depth=1.0)


class MissionSafetyDefaultsTests(unittest.TestCase):
    def test_dry_run_defaults_true(self):
        """mission_base must keep dry_run defaulting to True (CLAUDE.md safety rule)."""
        tree = ast.parse((ROOT / 'robotx_graey_2026/api/navigation/mission_base.py').read_text())
        defaults = {n.args[0].value: n.args[1] for n in ast.walk(tree)
                    if isinstance(n, ast.Call) and getattr(n.func, 'id', '') == 'p'
                    and len(n.args) == 2 and isinstance(n.args[0], ast.Constant)}
        self.assertIs(defaults['dry_run'].value, True)

    def test_waypoint_mission_does_not_override_dry_run(self):
        src = (ROOT / 'robotx_graey_2026/api/navigation/waypoint_mission.py').read_text()
        self.assertNotIn("p('dry_run'", src)
        self.assertNotIn('self.dry =', src)

    def test_waypoint_mission_has_no_gps_or_gui(self):
        tree = ast.parse((ROOT / 'robotx_graey_2026/api/navigation/waypoint_mission.py').read_text())
        imported = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
        for name in imported:
            for banned in ('gps', 'waypoint_logic', 'api.gui', 'api.comms', 'geographic'):
                self.assertNotIn(banned, name)


if __name__ == '__main__':
    unittest.main()
