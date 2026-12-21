#!/usr/bin/env python3
"""One OAK-D camera -> ROS 2 image topics (DepthAI v2 API).

Publishes, for camera `name` (forward or down):
  /graey/camera/<name>/image_raw             sensor_msgs/Image, bgr8 (for detectors and bags)
  /graey/camera/<name>/image_raw/compressed  sensor_msgs/CompressedImage, jpeg (for viewing over WiFi)

The device is chosen by MXID, so forward and down never swap after a reboot.
If the camera drops off USB, the node keeps retrying every `reconnect_s` seconds.
"""
import time

import cv2
import depthai as dai
from rclpy.node import Node
from sensor_msgs.msg import CompressedImage, Image

from robotx_graey_2026.api.node_util import run


def image_fields(frame):
    """(height, width, step, data) of a BGR uint8 frame for a bgr8 Image message."""
    h, w = frame.shape[:2]
    return h, w, w * 3, frame.tobytes()


class CameraNode(Node):
    def __init__(self):
        super().__init__('camera')
        p = self.declare_parameter
        p('name', 'forward')
        p('mxid', '')                           # empty = first free OAK-D (bench use only)
        p('width', 640)
        p('height', 360)
        p('fps', 15.0)
        p('jpeg_quality', 70)
        p('reconnect_s', 3.0)
        g = lambda k: self.get_parameter(k).value
        self.name, self.mxid = g('name'), g('mxid')
        self.size, self.fps = (g('width'), g('height')), g('fps')
        self.jpeg = [int(cv2.IMWRITE_JPEG_QUALITY), g('jpeg_quality')]
        self.reconnect_s = g('reconnect_s')
        base = f'/graey/camera/{self.name}/image_raw'
        self.raw_pub = self.create_publisher(Image, base, 5)
        self.jpg_pub = self.create_publisher(CompressedImage, base + '/compressed', 5)
        self.device = self.queue = None
        self.next_try = 0.0
        self.create_timer(1.0 / (2 * self.fps), self.poll)

    def pipeline(self):
        pipe = dai.Pipeline()
        cam = pipe.create(dai.node.ColorCamera)
        cam.setBoardSocket(dai.CameraBoardSocket.CAM_A)
        cam.setResolution(dai.ColorCameraProperties.SensorResolution.THE_1080_P)
        cam.setPreviewSize(*self.size)
        cam.setInterleaved(False)
        cam.setColorOrder(dai.ColorCameraProperties.ColorOrder.BGR)
        cam.setFps(self.fps)
        out = pipe.create(dai.node.XLinkOut)
        out.setStreamName('rgb')
        cam.preview.link(out.input)
        return pipe

    def connect(self):
        info = dai.DeviceInfo(self.mxid) if self.mxid else None
        self.device = dai.Device(self.pipeline(), info) if info else dai.Device(self.pipeline())
        self.queue = self.device.getOutputQueue('rgb', maxSize=2, blocking=False)
        self.get_logger().info(f'{self.name} camera connected: {self.device.getMxId()}')

    def drop(self, why):
        self.get_logger().warn(f'{self.name} camera lost ({why}); retrying in {self.reconnect_s:.0f} s')
        try:
            if self.device:
                self.device.close()
        except Exception:
            pass
        self.device = self.queue = None
        self.next_try = time.monotonic() + self.reconnect_s

    def poll(self):
        if self.device is None:
            if time.monotonic() < self.next_try:
                return
            try:
                self.connect()
            except Exception as ex:
                return self.drop(ex)
        try:
            pkt = self.queue.tryGet()
        except Exception as ex:
            return self.drop(ex)
        if pkt is None:
            return
        frame = pkt.getCvFrame()
        stamp = self.get_clock().now().to_msg()
        frame_id = f'camera_{self.name}'
        msg = Image(encoding='bgr8', is_bigendian=0)
        msg.header.stamp, msg.header.frame_id = stamp, frame_id
        msg.height, msg.width, msg.step, msg.data = image_fields(frame)
        self.raw_pub.publish(msg)
        if self.jpg_pub.get_subscription_count():
            ok, buf = cv2.imencode('.jpg', frame, self.jpeg)
            if ok:
                jpg = CompressedImage(format='jpeg', data=buf.tobytes())
                jpg.header.stamp, jpg.header.frame_id = stamp, frame_id
                self.jpg_pub.publish(jpg)

    def destroy_node(self):
        if self.device:
            self.device.close()
        super().destroy_node()


def main():
    run(CameraNode)


if __name__ == '__main__':
    main()
