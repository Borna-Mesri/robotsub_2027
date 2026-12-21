"""Camera node helpers. Needs numpy and the ROS/DepthAI imports of the container, not a camera."""
import unittest

import numpy as np

from robotx_graey_2026.api.vision.camera_node import image_fields


class CameraNodeTests(unittest.TestCase):
    def test_bgr_frame_to_image_fields(self):
        frame = np.zeros((360, 640, 3), np.uint8)
        frame[0, 0] = (1, 2, 3)
        h, w, step, data = image_fields(frame)
        self.assertEqual((h, w, step, len(data)), (360, 640, 1920, 360 * 640 * 3))
        self.assertEqual(data[:3], bytes((1, 2, 3)))


if __name__ == '__main__':
    unittest.main()
