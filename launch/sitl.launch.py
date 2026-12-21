"""Local SITL only: real Graey DVL bridge plus synthetic inputs."""
from pathlib import Path
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch.conditions import UnlessCondition
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    home_lat = LaunchConfiguration('home_lat')
    home_lon = LaunchConfiguration('home_lon')
    north = LaunchConfiguration('waypoint_north_m')
    east = LaunchConfiguration('waypoint_east_m')
    result_file = str(Path(__file__).resolve().parents[1] / 'sitl' / 'logs' / 'scenario-result.json')
    return LaunchDescription([
        DeclareLaunchArgument('interactive_waypoint', default_value='false'),
        DeclareLaunchArgument('control_fixture', default_value='false'),
        DeclareLaunchArgument('relative_yaw_offset_deg', default_value='0.0'),
        DeclareLaunchArgument('home_lat', default_value='32.9236125'),
        DeclareLaunchArgument('home_lon', default_value='-117.0385235'),
        DeclareLaunchArgument('waypoint_north_m', default_value='1.5'),
        DeclareLaunchArgument('waypoint_east_m', default_value='1.0'),
        DeclareLaunchArgument('result_file', default_value=result_file),
        Node(package='graey_onyx', executable='dvl_bridge',
             additional_env={'GRAEY_RUNTIME_SCOPE': 'sitl'}, name='nav_ekf_bridge',
             parameters=[{'enabled': True, 'sitl_depth_topic': '/graey/sitl/depth_m'}], output='screen'),
        Node(package='graey_onyx', executable='sitl_sensor_sim',
             parameters=[{'truth_only': True, 'control_fixture': ParameterValue(LaunchConfiguration('control_fixture'), value_type=bool), 'relative_yaw_offset_deg': ParameterValue(
                 LaunchConfiguration('relative_yaw_offset_deg'), value_type=float)}],
             name='sitl_sensor_sim', output='screen'),
        Node(package='graey_onyx', executable='sitl_mission',
             condition=UnlessCondition(LaunchConfiguration('interactive_waypoint')),
             name='sitl_mission', parameters=[{
                 'home_lat': ParameterValue(home_lat, value_type=float),
                 'home_lon': ParameterValue(home_lon, value_type=float),
                 'waypoint_north_m': ParameterValue(north, value_type=float),
                 'waypoint_east_m': ParameterValue(east, value_type=float),
                 'result_file': LaunchConfiguration('result_file')}], output='screen'),
    ])
