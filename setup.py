from setuptools import setup, find_packages
from glob import glob
import os

package_name = 'robotx_graey_2026'

setup(
    name=package_name,
    version='0.1.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        (os.path.join('share', package_name, 'launch'), glob('launch/*.launch.py')),
        (os.path.join('share', package_name, 'params'), glob('params/*.parm')),
    ] + [(os.path.join('share', package_name, d), glob(d + '/*.yaml')) for d in glob('config/*')],
    install_requires=['setuptools', 'numpy'],
    zip_safe=True,
    maintainer='Chris',
    maintainer_email='chrismartin.ee.ucsd@gmail.com',
    description='Graey AUV - RoboSub 2027 (forked from robotx_graey_2026, MIT)',
    license='MIT',
    entry_points={
        'console_scripts': [
            'telemetry_gateway = robotx_graey_2026.api.pixhawk.telemetry_gateway:main',
            'kill_switch = robotx_graey_2026.api.pixhawk.kill_switch:main',
            'dvl_node = robotx_graey_2026.api.navigation.dvl_node:main',
            'vn100_node = robotx_graey_2026.api.navigation.vn100_node:main',
            'fused_nav_bridge = robotx_graey_2026.api.navigation.fused_nav_bridge:main',
            'navigation_supervisor = robotx_graey_2026.api.navigation.navigation_supervisor:main',
            'sitl_sensor_sim = robotx_graey_2026.api.navigation.sitl_sensor_sim:main',
            'sitl_mission = robotx_graey_2026.api.navigation.sitl_mission:main',
            'waypoint_mission = robotx_graey_2026.api.navigation.waypoint_mission:main',
            'robosub_mission = robotx_graey_2026.api.navigation.robosub_mission:main',
            'camera_node = robotx_graey_2026.api.vision.camera_node:main',
        ],
    },
)
