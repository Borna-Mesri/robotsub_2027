#!/usr/bin/env python3
"""DVL + VN-100 + pressure -> one MAVLink ODOMETRY stream for the Cube's EKF.

Replaces the RobotX GPS/north-alignment bridge. No GPS: position is dead-reckoned
from DVL velocity rotated by the VN-100 attitude, depth comes from the Cube's
pressure sensor. The Cube's EKF3 sources are external nav (EK3_SRCn_POSXY/VELXY/
POSZ/YAW = 6, VISO_TYPE = 1), so this ODOMETRY is its position, depth and heading.

Sends nothing unless `enabled` (launch arg odometry_enabled) is true. With it on:
  - ODOMETRY at 20 Hz while VN-100 and depth are fresh and the DVL is valid,
  - for up to `dvl_coast_s` after the DVL drops out it coasts on the last velocity
    (quality 40), then stops sending so the Cube's EKF fails over instead of
    trusting a stale position,
  - SET_GPS_GLOBAL_ORIGIN once if the Cube reports no EKF origin (GUIDED needs one).
Status (always published): /graey/navigation/status, JSON.
"""
import json
import math
import time

from rcl_interfaces.msg import ParameterDescriptor
from rclpy.node import Node
from sensor_msgs.msg import Imu
from std_msgs.msg import Float32, String

from graey_onyx.api.node_util import run
from graey_onyx.api.pixhawk.mavlink import Link

G = 9.80665
FRESH_S = 0.5
# Cube EKF3 settings this ODOMETRY stream assumes (same names on ArduSub 4.5 and 4.7).
CUBE_PROFILE = {'AHRS_EKF_TYPE': 3, 'EK3_ENABLE': 1, 'VISO_TYPE': 1, 'EK3_SRC_OPTIONS': 0}
for _slot in (1, 2, 3):
    for _axis, _value in dict(POSXY=6, VELXY=6, POSZ=6, VELZ=0, YAW=6).items():
        CUBE_PROFILE[f'EK3_SRC{_slot}_{_axis}'] = _value
PRESSURE_IDS = {'SCALED_PRESSURE': 29, 'SCALED_PRESSURE2': 137, 'SCALED_PRESSURE3': 143}


def yaw(q):
    w, x, y, z = q
    return math.degrees(math.atan2(2*(w*z+x*y), 1-2*(y*y+z*z)))


def yaw_rotate(q, degrees):
    """Rotate attitude q (w, x, y, z) about the vertical by `degrees`."""
    a, b = math.cos(math.radians(degrees)/2), math.sin(math.radians(degrees)/2)
    w, x, y, z = q
    return (a*w-b*z, a*x-b*y, a*y+b*x, a*z+b*w)


def rotate(q, v):
    """Body vector v -> world (NED) frame by unit quaternion q (w, x, y, z)."""
    w, x, y, z = q
    a, b, c = v
    tx, ty, tz = 2*(y*c-z*b), 2*(z*a-x*c), 2*(x*b-y*a)
    return (a+w*tx+y*tz-z*ty, b+w*ty+z*tx-x*tz, c+w*tz+x*ty-y*tx)


class DeadReckoner:
    """Pure state, no ROS: integrate DVL velocity into a local NED position."""

    def __init__(self, yaw_offset_deg=0.0, coast_s=2.0, max_speed=5.0):
        self.yaw_offset, self.coast_s, self.max_speed = yaw_offset_deg, coast_s, max_speed
        self.n = self.e = 0.0
        self.q = self.rates = None
        self.imu_at = self.depth_at = self.dvl_at = self.integrated_at = None
        self.depth = None
        self.velocity = (0.0, 0.0, 0.0)          # body frame, last valid DVL
        self.world_velocity = (0.0, 0.0)         # north, east

    def imu(self, now, q, rates):
        norm = math.sqrt(sum(v*v for v in q))
        if not all(math.isfinite(v) for v in (*q, *rates)) or not 0.9 < norm < 1.1:
            return False
        self.q = yaw_rotate(tuple(v/norm for v in q), self.yaw_offset)
        self.rates, self.imu_at = tuple(rates), now
        return True

    def set_depth(self, now, depth):
        if math.isfinite(depth) and -0.5 <= depth <= 50.0:
            self.depth, self.depth_at = depth, now

    def fresh(self, stamp, now, limit=FRESH_S):
        return stamp is not None and 0 <= now-stamp <= limit

    def advance(self, now):
        """Integrate the current world velocity up to `now` (coasting included)."""
        if self.integrated_at is not None and self.dvl_coasting_ok(now):
            dt = min(now-self.integrated_at, FRESH_S)
            self.n += self.world_velocity[0]*dt
            self.e += self.world_velocity[1]*dt
        self.integrated_at = now

    def dvl(self, now, velocity, valid):
        good = (valid and len(velocity) == 3 and all(math.isfinite(v) for v in velocity)
                and math.sqrt(sum(v*v for v in velocity)) <= self.max_speed)
        if not good or not self.fresh(self.imu_at, now):
            return False
        self.advance(now)
        self.velocity = tuple(velocity)
        world = rotate(self.q, velocity)
        self.world_velocity = (world[0], world[1])
        self.dvl_at = now
        return True

    def dvl_coasting_ok(self, now):
        return self.fresh(self.dvl_at, now, self.coast_s)

    def output(self, now):
        """(position, q, body_velocity, rates, quality) to send, or (None, reason)."""
        if not self.fresh(self.imu_at, now):
            return None, 'VN-100 attitude stale'
        if not self.fresh(self.depth_at, now):
            return None, 'depth stale or not zeroed'
        if self.dvl_at is None:
            return None, 'no valid DVL velocity yet'
        if not self.dvl_coasting_ok(now):
            return None, f'DVL lost for more than {self.coast_s:g} s'
        self.advance(now)
        quality = 80 if self.fresh(self.dvl_at, now) else 40
        return ((self.n, self.e, self.depth), self.q, self.velocity, self.rates, quality), 'ok'


class DVLBridge(Node):
    def __init__(self):
        super().__init__('nav_ekf_bridge')
        ro = ParameterDescriptor(read_only=True, description='restart required')
        defaults = dict(enabled=False, mavlink='udpout:127.0.0.1:14551',
                        pressure_message='SCALED_PRESSURE3', water_density=1000.0,
                        surface_pressure_hpa=0.0, yaw_offset_deg=0.0, dvl_coast_s=2.0,
                        origin_lat=0.0, origin_lon=0.0, sitl_depth_topic='')
        for name, value in defaults.items():
            self.declare_parameter(name, value, ro)
        self.cfg = {k: self.get_parameter(k).value for k in defaults}
        if self.cfg['pressure_message'] not in PRESSURE_IDS:
            raise ValueError('pressure_message must be SCALED_PRESSURE, 2 or 3')
        self.dr = DeadReckoner(self.cfg['yaw_offset_deg'], self.cfg['dvl_coast_s'])
        # 0 = zero from the first disarmed readings, i.e. start the stack at the surface.
        self.surface_hpa = self.cfg['surface_pressure_hpa'] or None
        self.zero_samples = []
        self.armed = None
        self.origin_seen = False
        self.origin_sent = False
        self.started = time.monotonic()
        self.sending = False
        self.reason = 'starting'
        self.link = Link(self.cfg['mavlink'], 197, self.get_logger(), node=self,
                         kinds=('HEARTBEAT', 'GPS_GLOBAL_ORIGIN', self.cfg['pressure_message']))
        self.pub = self.create_publisher(String, '/graey/navigation/status', 10)
        self.create_subscription(Imu, '/graey/vn100/imu', self.on_imu, 20)
        self.create_subscription(String, '/graey/dvl/sample', self.on_dvl, 20)
        if self.cfg['sitl_depth_topic']:
            self.create_subscription(Float32, self.cfg['sitl_depth_topic'],
                                     lambda m: self.dr.set_depth(time.monotonic(), m.data), 20)
        self.create_timer(0.05, self.tick)
        self.create_timer(1.0, self.request_streams)
        self.create_timer(0.5, self.publish_status)
        if self.cfg['enabled']:
            self.get_logger().warn('odometry ENABLED: sending ODOMETRY to the Cube')

    def on_imu(self, m):
        q, r = m.orientation, m.angular_velocity
        self.dr.imu(time.monotonic(), (q.w, q.x, q.y, q.z), (r.x, r.y, r.z))

    def on_dvl(self, m):
        try:
            d = json.loads(m.data)
            self.dr.dvl(time.monotonic(), tuple(d['velocity']), bool(d['valid']))
        except (ValueError, TypeError, KeyError):
            pass

    def consume(self, kind, m):
        now = time.monotonic()
        if kind == 'HEARTBEAT':
            self.armed = bool(m.base_mode & 128)
        elif kind == 'GPS_GLOBAL_ORIGIN':
            self.origin_seen = True
        elif kind == self.cfg['pressure_message']:
            self.on_pressure(now, m.press_abs)

    def on_pressure(self, now, hpa):
        if not math.isfinite(hpa) or self.cfg['sitl_depth_topic']:
            return
        if self.surface_hpa is None:
            if self.armed is False:               # never zero while armed (could be underwater)
                self.zero_samples.append(hpa)
                if len(self.zero_samples) >= 20:
                    self.surface_hpa = sorted(self.zero_samples)[10]
                    self.get_logger().info(f'surface pressure zeroed at {self.surface_hpa:.1f} hPa')
            return
        self.dr.set_depth(now, (hpa-self.surface_hpa)*100/(self.cfg['water_density']*G))

    def request_streams(self):
        for mid in (PRESSURE_IDS[self.cfg['pressure_message']], 49):   # 49 = GPS_GLOBAL_ORIGIN
            self.link.command(511, mid, 100000)                         # SET_MESSAGE_INTERVAL 10 Hz

    def tick(self):
        self.link.drain(self.consume)
        now = time.monotonic()
        out, self.reason = self.dr.output(now)
        self.sending = bool(self.cfg['enabled'] and out)
        if not self.sending:
            return
        pos, q, vel, rates, quality = out
        self.link.odometry(pos, q, vel, rates, quality=quality)
        if not self.origin_seen and not self.origin_sent and now-self.started > 5.0:
            self.link.send('set_gps_global_origin_send', 1,
                           int(self.cfg['origin_lat']*1e7), int(self.cfg['origin_lon']*1e7), 0)
            self.origin_sent = True
            self.get_logger().info('Cube had no EKF origin: set it to origin_lat/origin_lon')

    def publish_status(self):
        now = time.monotonic()
        dr = self.dr
        status = dict(
            navigation_ready=self.sending, enabled=self.cfg['enabled'], reason=self.reason,
            position_ned=[dr.n, dr.e, dr.depth], depth_m=dr.depth,
            heading_deg=yaw(dr.q) % 360 if dr.q else None,
            inputs=dict(vn100=dr.fresh(dr.imu_at, now), depth=dr.fresh(dr.depth_at, now),
                        dvl=dr.fresh(dr.dvl_at, now)),
            surface_pressure_hpa=self.surface_hpa, cube_origin=self.origin_seen,
            published_monotonic=now)
        self.pub.publish(String(data=json.dumps(status)))


def main():
    run(DVLBridge, ownership='nav_ekf_bridge')
