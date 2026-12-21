"""Graey core stack (RoboSub 2027): kill switch, DVL/VN-100 navigation, telemetry.

MAVProxy is NOT started here - it owns the Pixhawk serial port and must be
running first. On Graey both are systemd services (graey-mavproxy, graey-ros),
so this normally starts itself on boot; run it by hand only after
    sudo systemctl stop graey-ros

    ros2 launch robotx_graey_2026 core.launch.py

Sensor/control nodes respawn; the stateful navigation bridge deliberately does
not. Its position starts at zero, so recovery requires frame revalidation.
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

PKG = 'robotx_graey_2026'

RESPAWN = {'respawn': True, 'respawn_delay': 2.0}


def generate_launch_description():
    config=LaunchConfiguration('params_file')
    return LaunchDescription([
        DeclareLaunchArgument('vehicle',default_value=os.environ.get('ROBOSUB_VEHICLE','graey'),
            description='Vehicle config folder under config/ (graey, later onyx)'),
        DeclareLaunchArgument('params_file',default_value=[os.path.join(get_package_share_directory(PKG),'config',''),LaunchConfiguration('vehicle'),'/params.yaml']),
        DeclareLaunchArgument('continuous_fusion', default_value='true',
            description='Pressure-gated external odometry; disabled pending commissioning'),
        DeclareLaunchArgument('surface_pressure_hpa', default_value='0.0',
            description='Measured confirmed-surface pressure for experimental bridge; zero disables depth'),
        DeclareLaunchArgument('odometry_enabled', default_value='false',
            description='Permit output only after automatic north alignment and sensor/profile checks'),
        DeclareLaunchArgument('mission_commissioned', default_value='false',
            description='Enable supervisor after live Cube fusion and mission checks'),
        DeclareLaunchArgument('waypoint_mission_enabled',default_value='false',
            description='Start the RoboSub waypoint mission (waits for RC start; dry_run stays true unless set)'),
        DeclareLaunchArgument('robosub_mission_enabled',default_value='false',
            description='Start the RoboSub competition run (waits for RC start; dry_run stays true unless set)'),
        DeclareLaunchArgument('dry_run',default_value='true',
            description='Mission dry run: print the plan only. Set false ONLY in the water with a person on the kill'),
        Node(package=PKG, executable='telemetry_gateway', name='telemetry_gateway', parameters=[config],output='screen', **RESPAWN),
        # Belongs in the CORE stack, not the mission: SA must kill whether or not a
        # mission happens to be loaded.
        Node(package=PKG, executable='kill_switch', name='kill_switch', parameters=[config],output='screen', **RESPAWN),
        Node(package=PKG, executable='dvl_node', name='dvl_node', parameters=[config],output='screen', **RESPAWN),
        # Operator removed the temporary yaw correction on 2026-10-11.
        # Retain the separate physical roll mounting transform.
        Node(package=PKG, executable='vn100_node', name='vn100_node',
             parameters=[config], output='screen', **RESPAWN),
        Node(package=PKG, executable='fused_nav_bridge', name='nav_ekf_bridge',
             parameters=[config,{'enabled': ParameterValue(LaunchConfiguration('odometry_enabled'), value_type=bool),
                 'auto_north_alignment': True, 'require_disarmed_start': True,
                 'surface_pressure_hpa': ParameterValue(
                 LaunchConfiguration('surface_pressure_hpa'), value_type=float)}], output='screen', respawn=False),
        Node(package=PKG, executable='navigation_supervisor', name='navigation_supervisor',
             parameters=[config,{'active': ParameterValue(LaunchConfiguration('mission_commissioned'), value_type=bool),
                 'vehicle_validation_complete': ParameterValue(LaunchConfiguration('mission_commissioned'), value_type=bool),
                 'continuous_fusion': ParameterValue(
                 LaunchConfiguration('continuous_fusion'), value_type=bool)}], output='screen', **RESPAWN),
        # RoboSub waypoint mission. Off by default; it waits for an RC start edge and
        # stays in dry_run unless dry_run:=false is passed. Waypoints come from params_file.
        Node(package=PKG,executable='waypoint_mission',name='waypoint_mission',
             condition=IfCondition(LaunchConfiguration('waypoint_mission_enabled')),
             parameters=[config,{'rc_start':True,
                 'dry_run':ParameterValue(LaunchConfiguration('dry_run'),value_type=bool)}],
             output='screen',respawn=False),
        Node(package=PKG,executable='robosub_mission',name='robosub_mission',
             condition=IfCondition(LaunchConfiguration('robosub_mission_enabled')),
             parameters=[config,{'rc_start':True,
                 'dry_run':ParameterValue(LaunchConfiguration('dry_run'),value_type=bool)}],
             output='screen',respawn=False),
    ])

