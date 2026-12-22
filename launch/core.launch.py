"""Graey core stack (RoboSub 2027): kill switch, DVL/VN-100 navigation, telemetry.

MAVProxy is NOT started here - it owns the Pixhawk serial port and must be
running first. On Graey both are systemd services (graey-mavproxy, graey-ros),
so this normally starts itself on boot; run it by hand only after
    sudo systemctl stop graey-ros

    ros2 launch graey_onyx core.launch.py

Sensor/control nodes respawn; the DVL bridge deliberately does not: its position
and surface-pressure zero start fresh, which is only right at the surface.
ros2 launch does NOT restart a dead node on its own, and
graey-ros.service only restarts when the launch PROCESS exits - so before this, one
node crashing left a permanent hole in the stack while everything else kept running.
Restart=always covers the service; this covers the nodes inside it.
"""
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch.conditions import IfCondition
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue
from ament_index_python.packages import get_package_share_directory
import os

PKG = 'graey_onyx'

RESPAWN = {'respawn': True, 'respawn_delay': 2.0}


def generate_launch_description():
    config=LaunchConfiguration('params_file')
    return LaunchDescription([
        DeclareLaunchArgument('vehicle',default_value=os.environ.get('ROBOSUB_VEHICLE','graey'),
            description='Vehicle config folder under config/ (graey, later onyx)'),
        DeclareLaunchArgument('params_file',default_value=[os.path.join(get_package_share_directory(PKG),'config',''),LaunchConfiguration('vehicle'),'/params.yaml']),
        DeclareLaunchArgument('odometry_enabled', default_value='false',
            description='Send DVL odometry to the Cube EKF. Turn on only after DVL commissioning'),
        DeclareLaunchArgument('waypoint_mission_enabled',default_value='false',
            description='Start the RoboSub waypoint mission (waits for RC start; dry_run stays true unless set)'),
        DeclareLaunchArgument('robosub_mission_enabled',default_value='false',
            description='Start the RoboSub competition run (waits for RC start; dry_run stays true unless set)'),
        DeclareLaunchArgument('navigation_supervised',default_value='true',
            description='Missions wait for and stop on dvl_bridge navigation_ready. false only for print-only runs on land'),
        DeclareLaunchArgument('dry_run',default_value='true',
            description='Mission dry run: print the plan only. Set false ONLY in the water with a person on the kill'),
        Node(package=PKG, executable='telemetry_gateway', name='telemetry_gateway', parameters=[config],output='screen', **RESPAWN),
        # Belongs in the CORE stack, not the mission: SA must kill whether or not a
        # mission happens to be loaded.
        Node(package=PKG, executable='kill_switch', name='kill_switch', parameters=[config],output='screen', **RESPAWN),
        Node(package=PKG, executable='dvl_node', name='dvl_node', parameters=[config],output='screen', **RESPAWN),
        Node(package=PKG, executable='led_node', name='led_node', parameters=[config],output='screen', **RESPAWN),
        # Operator removed the temporary yaw correction on 2026-10-11.
        # Retain the separate physical roll mounting transform.
        Node(package=PKG, executable='vn100_node', name='vn100_node',
             parameters=[config], output='screen', **RESPAWN),
        Node(package=PKG, executable='dvl_bridge', name='nav_ekf_bridge',
             parameters=[config,{'enabled': ParameterValue(LaunchConfiguration('odometry_enabled'), value_type=bool)}],
             output='screen', respawn=False),
        # RoboSub waypoint mission. Off by default; it waits for an RC start edge and
        # stays in dry_run unless dry_run:=false is passed. Waypoints come from params_file.
        Node(package=PKG,executable='waypoint_mission',name='waypoint_mission',
             condition=IfCondition(LaunchConfiguration('waypoint_mission_enabled')),
             parameters=[config,{'rc_start':True,
                 'dry_run':ParameterValue(LaunchConfiguration('dry_run'),value_type=bool),
                 'navigation_supervised':ParameterValue(LaunchConfiguration('navigation_supervised'),value_type=bool)}],
             output='screen',respawn=False),
        Node(package=PKG,executable='robosub_mission',name='robosub_mission',
             condition=IfCondition(LaunchConfiguration('robosub_mission_enabled')),
             parameters=[config,{'rc_start':True,
                 'dry_run':ParameterValue(LaunchConfiguration('dry_run'),value_type=bool),
                 'navigation_supervised':ParameterValue(LaunchConfiguration('navigation_supervised'),value_type=bool)}],
             output='screen',respawn=False),
    ])

