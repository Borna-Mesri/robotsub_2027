#!/usr/bin/env python3
"""Status LED: RED killed/disarmed, YELLOW armed manual, GREEN armed autonomous.

Reads the kill switch status and writes one ASCII char to the LED board at 5 Hz:
'1' RED, '2' YELLOW, '3' GREEN (the old firmware/LED protocol).
Stale status shows RED, so the light never claims more than it can see.
"""
import json
import time

import serial
from rcl_interfaces.msg import ParameterDescriptor
from rclpy.node import Node
from std_msgs.msg import String

from graey_onyx.api.node_util import run

STATUS_TOPIC = '/graey/control_watchdog/status'   # kill_switch status
DEFAULT_PORT = '/dev/serial/by-id/usb-Raspberry_Pi_Pico_2_7C8B34F1D874256A-if00'
STALE_S = 1.0
RED, YELLOW, GREEN = b'1', b'2', b'3'


def colour(status, now):
    """status: last kill switch status dict (or None), now: time.monotonic()."""
    if not status or now - status.get('published_monotonic', -1e9) > STALE_S:
        return RED
    if (status.get('armed') is not True or status.get('sa_active') is not False
            or status.get('esc_commanded_on') is not True or status.get('inhibit')):
        return RED
    return GREEN if status.get('autonomous') is True else YELLOW


class LedNode(Node):
    def __init__(self):
        super().__init__('led_node')
        ro = ParameterDescriptor(read_only=True, description='restart required')
        self.port = self.declare_parameter('port', DEFAULT_PORT, ro).value
        self.baud = self.declare_parameter('baud', 115200, ro).value
        self.status = None
        self.ser = None
        self.shown = None
        self.create_subscription(String, STATUS_TOPIC, self.on_status, 10)
        self.create_timer(0.2, self.tick)

    def on_status(self, msg):
        try:
            self.status = json.loads(msg.data)
        except ValueError:
            pass

    def tick(self):
        if self.ser is None:
            try:
                self.ser = serial.Serial(self.port, self.baud, timeout=0.2, write_timeout=0.2)
                self.get_logger().info(f'LED serial open on {self.port}')
            except (OSError, serial.SerialException) as e:
                self.get_logger().warn(f'LED serial open failed: {e}', throttle_duration_sec=30)
                return
        c = colour(self.status, time.monotonic())
        try:
            self.ser.reset_input_buffer()          # firmware may echo; nobody reads it
            self.ser.write(c)
        except (OSError, serial.SerialException) as e:
            self.get_logger().warn(f'LED write failed, reconnecting: {e}')
            self.ser = None
            return
        if c != self.shown:
            self.get_logger().info('LED ' + {RED: 'RED (killed/disarmed)', YELLOW: 'YELLOW (manual)',
                                             GREEN: 'GREEN (autonomous)'}[c])
            self.shown = c


def main():
    run(LedNode, ownership='led_node')
