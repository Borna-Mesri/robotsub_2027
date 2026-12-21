"""Both OAK-D cameras as ROS 2 image topics: /graey/camera/{forward,down}/image_raw[/compressed].

    ros2 launch robotx_graey_2026 cameras.launch.py              # + Foxglove viewer on port 8765
    ros2 launch robotx_graey_2026 cameras.launch.py viewer:=false

Device MXIDs and resolution come from config/<vehicle>/params.yaml (camera_forward, camera_down).
"""
import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node

PKG = 'robotx_graey_2026'


def generate_launch_description():
    config = LaunchConfiguration('params_file')
    return LaunchDescription([
        DeclareLaunchArgument('vehicle', default_value=os.environ.get('ROBOSUB_VEHICLE', 'graey')),
        DeclareLaunchArgument('params_file', default_value=[
            os.path.join(get_package_share_directory(PKG), 'config', ''), LaunchConfiguration('vehicle'), '/params.yaml']),
        *[Node(package=PKG, executable='camera_node', name=f'camera_{cam}', parameters=[config],
               output='screen', respawn=True, respawn_delay=2.0) for cam in ('forward', 'down')],
        # Live view from a laptop: open Foxglove, connect to ws://<sub-ip>:8765, add an Image panel
        # on /graey/camera/<name>/image_raw/compressed.
        DeclareLaunchArgument('viewer', default_value='true'),
        Node(package='foxglove_bridge', executable='foxglove_bridge', name='foxglove_bridge',
             condition=IfCondition(LaunchConfiguration('viewer')),
             parameters=[{'port': 8765, 'topic_whitelist': ['/graey/camera/.*/compressed']}], output='screen'),
    ])
