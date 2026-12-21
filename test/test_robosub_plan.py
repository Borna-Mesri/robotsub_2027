"""RoboSub 2026 mission plan checks. No ROS needed."""
import math
import unittest

from robotx_graey_2026.api.navigation import robosub_plan as plan


class RobosubPlanTests(unittest.TestCase):
    def test_gate_must_be_first_and_return_home_last(self):
        self.assertEqual(plan.validate_tasks(['gate', 'slalom', 'return_home']), ['gate', 'slalom', 'return_home'])
        for bad in ([], ['slalom', 'gate'], ['gate', 'return_home', 'bins'], ['gate', 'gate'], ['gate', 'buoy']):
            with self.assertRaises(ValueError):
                plan.validate_tasks(bad)

    def test_gate_offset_puts_sub_in_middle_of_role_half(self):
        self.assertAlmostEqual(plan.gate_right_offset('right'), 0.75)
        self.assertAlmostEqual(plan.gate_right_offset('left'), -0.75)
        with self.assertRaises(ValueError):
            plan.gate_right_offset('middle')

    def test_style_turns_keep_going_the_same_way(self):
        yaws = plan.style_yaws(0.0, 4)
        steps = [plan.wrap(b - a) for a, b in zip([0.0] + yaws, yaws)]
        for s in steps:
            self.assertAlmostEqual(s, math.pi / 2)          # never back to the previous orientation
        self.assertAlmostEqual(plan.wrap(yaws[-1]), 0.0)    # four turns end facing forward
        self.assertEqual(plan.style_yaws(1.0, 0), [])

    def test_style_limits(self):
        for turns, direction in ((9, 1), (-1, 1), (2, 0)):
            with self.assertRaises(ValueError):
                plan.style_yaws(0.0, turns, direction)

    def test_describe_marks_unbuilt_tasks(self):
        text = plan.describe(['gate', 'torpedoes'])
        self.assertIn('runs', text)
        self.assertIn('SKIPPED, needs vision, hydrophones, torpedoes', text)


if __name__ == '__main__':
    unittest.main()
