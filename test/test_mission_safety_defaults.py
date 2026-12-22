"""Mission safety defaults that live in source and config, checked without ROS."""
import ast
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def mission_defaults():
    tree = ast.parse((ROOT / 'graey_onyx/api/navigation/mission_base.py').read_text())
    return {c.args[0].value: c.args[1].value for c in ast.walk(tree)
            if isinstance(c, ast.Call) and getattr(c.func, 'id', None) == 'p'
            and len(c.args) == 2 and isinstance(c.args[1], ast.Constant)}


class MissionSafetyDefaults(unittest.TestCase):
    def test_mission_abort_is_the_kill_switch_sa_channel(self):
        params = (ROOT / 'config/graey/params.yaml').read_text()
        kill_channel = int(re.search(r'kill_channel:\s*(\d+)', params).group(1))
        self.assertEqual(mission_defaults()['rc_abort_channel'], kill_channel)

    def test_missions_require_navigation_by_default(self):
        self.assertIs(mission_defaults()['navigation_supervised'], True)
        params = (ROOT / 'config/graey/params.yaml').read_text()
        self.assertEqual(params.count('navigation_abort_policy: pilot_takeover'), 2)


if __name__ == '__main__':
    unittest.main()
