"""DVL bridge dead reckoning: pure math, no ROS or Cube."""
import math
import unittest

from graey_onyx.api.navigation.dvl_bridge import DeadReckoner, CUBE_PROFILE, rotate, yaw


def heading(deg):
    """Level attitude quaternion (w, x, y, z) facing `deg` from north."""
    h = math.radians(deg)/2
    return (math.cos(h), 0.0, 0.0, math.sin(h))


class DeadReckonerTests(unittest.TestCase):
    def ready(self, deg=0.0, **kw):
        d = DeadReckoner(**kw)
        d.imu(0.0, heading(deg), (0.0, 0.0, 0.0))
        d.set_depth(0.0, 1.0)
        return d

    def drive(self, d, velocity, seconds, deg=0.0, step=0.1):
        t = d.dvl_at or 0.0
        for i in range(1, int(round(seconds/step))+1):
            now = t+i*step
            d.imu(now, heading(deg), (0.0, 0.0, 0.0))
            d.set_depth(now, 1.0)
            d.dvl(now, velocity, True)
        return now

    def test_forward_facing_east_moves_east(self):
        d = self.ready(90.0)
        d.dvl(0.0, (0.5, 0.0, 0.0), True)
        now = self.drive(d, (0.5, 0.0, 0.0), 2.0, deg=90.0)
        out, reason = d.output(now)
        (n, e, z), q, vel, rates, quality = out
        self.assertEqual(reason, 'ok')
        self.assertAlmostEqual(n, 0.0, places=6)
        self.assertAlmostEqual(e, 1.0, places=6)
        self.assertEqual(z, 1.0)
        self.assertEqual(quality, 80)
        self.assertAlmostEqual(yaw(q), 90.0, places=6)

    def test_needs_all_inputs_before_sending(self):
        d = DeadReckoner()
        self.assertEqual(d.output(0.0)[1], 'VN-100 attitude stale')
        d.imu(0.0, heading(0), (0, 0, 0))
        self.assertEqual(d.output(0.0)[1], 'depth stale or not zeroed')
        d.set_depth(0.0, 0.5)
        self.assertEqual(d.output(0.0)[1], 'no valid DVL velocity yet')
        self.assertFalse(d.dvl(0.0, (9.0, 0, 0), True))      # faster than 5 m/s: rejected
        self.assertFalse(d.dvl(0.0, (0.1, 0, 0), False))     # DVL says invalid
        self.assertTrue(d.dvl(0.0, (0.1, 0, 0), True))
        self.assertIsNotNone(d.output(0.0)[0])

    def test_coasts_then_stops_after_dvl_loss(self):
        d = self.ready(0.0, coast_s=2.0)
        d.dvl(0.0, (1.0, 0.0, 0.0), True)
        for t in (0.4, 0.8, 1.2, 1.6, 1.9):                  # DVL silent, VN and depth fresh
            d.imu(t, heading(0), (0, 0, 0))
            d.set_depth(t, 1.0)
            out, _ = d.output(t)
        self.assertEqual(out[4], 40)                         # coasting quality
        self.assertAlmostEqual(out[0][0], 1.9, places=6)     # kept moving at the last velocity
        d.imu(2.3, heading(0), (0, 0, 0))
        d.set_depth(2.3, 1.0)
        out, reason = d.output(2.3)
        self.assertIsNone(out)
        self.assertIn('DVL lost', reason)

    def test_yaw_offset_rotates_heading_and_track(self):
        d = self.ready(0.0, yaw_offset_deg=90.0)
        d.dvl(0.0, (1.0, 0.0, 0.0), True)
        now = self.drive(d, (1.0, 0.0, 0.0), 1.0, deg=0.0)
        (n, e, _), q, *_ = d.output(now)[0]
        self.assertAlmostEqual(yaw(q), 90.0, places=6)
        self.assertAlmostEqual(e, 1.0, places=6)

    def test_rejects_bad_inputs(self):
        d = DeadReckoner()
        self.assertFalse(d.imu(0.0, (2.0, 0, 0, 0), (0, 0, 0)))
        self.assertFalse(d.imu(0.0, (math.nan, 0, 0, 1), (0, 0, 0)))
        d.set_depth(0.0, math.nan)
        d.set_depth(0.0, 80.0)
        self.assertIsNone(d.depth)

    def test_rotate_and_profile(self):
        v = rotate(heading(90), (1.0, 0.0, 0.0))
        self.assertAlmostEqual(v[0], 0.0, places=9)
        self.assertAlmostEqual(v[1], 1.0, places=9)
        self.assertEqual(CUBE_PROFILE['EK3_SRC1_POSXY'], 6)
        self.assertEqual(CUBE_PROFILE['VISO_TYPE'], 1)


if __name__ == '__main__':
    unittest.main()
