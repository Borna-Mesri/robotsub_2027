import sys
import unittest
from unittest.mock import MagicMock

for name in ('rclpy', 'rclpy.node', 'rcl_interfaces', 'rcl_interfaces.msg', 'std_msgs', 'std_msgs.msg'):
    sys.modules.setdefault(name, MagicMock())

from graey_onyx.api.led.led_node import GREEN, RED, YELLOW, colour  # noqa: E402

LIVE = dict(published_monotonic=10.0, armed=True, sa_active=False,
            esc_commanded_on=True, inhibit=None, autonomous=False)


class LedColourTests(unittest.TestCase):
    def test_armed_manual_yellow_autonomous_green(self):
        self.assertEqual(colour(LIVE, 10.5), YELLOW)
        self.assertEqual(colour(dict(LIVE, autonomous=True), 10.5), GREEN)

    def test_killed_disarmed_inhibited_or_stale_is_red(self):
        for change in (dict(armed=False), dict(sa_active=True), dict(esc_commanded_on=False),
                       dict(inhibit='STARTUP'), dict(autonomous=True, armed=False)):
            self.assertEqual(colour(dict(LIVE, **change), 10.5), RED, change)
        self.assertEqual(colour(None, 10.0), RED)
        self.assertEqual(colour(LIVE, 11.5), RED)
