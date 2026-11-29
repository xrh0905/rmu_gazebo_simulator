# Copyright 2025 Lihan Chen
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""RMUL 2027 simulator plus pb2025_sentry_nav on the red standard robot."""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import (
    DeclareLaunchArgument,
    IncludeLaunchDescription,
    TimerAction,
)
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration


def generate_launch_description():
    simulator_share = get_package_share_directory("rmu_gazebo_simulator")
    nav_share = get_package_share_directory("pb2025_nav_bringup")

    namespace = LaunchConfiguration("namespace")
    headless = LaunchConfiguration("headless")
    use_rviz = LaunchConfiguration("use_rviz")
    slam = LaunchConfiguration("slam")
    localization_mode = LaunchConfiguration("localization_mode")

    sim = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(simulator_share, "launch", "bringup_sim.launch.py")
        ),
        launch_arguments={
            "headless": headless,
            "zones_rviz": "false",
        }.items(),
    )

    nav = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(nav_share, "launch", "rm_navigation_simulation_launch.py")
        ),
        launch_arguments={
            "world": "rmul_2027",
            "namespace": namespace,
            "use_rviz": use_rviz,
            "slam": slam,
            "localization_mode": localization_mode,
        }.items(),
    )

    return LaunchDescription(
        [
            DeclareLaunchArgument(
                "namespace",
                default_value="red_standard_robot1",
                description="Robot namespace shared by simulator and navigation",
            ),
            DeclareLaunchArgument(
                "headless",
                default_value="false",
                description="Run Gazebo without a GUI window",
            ),
            DeclareLaunchArgument(
                "use_rviz",
                default_value="true",
                description="Start the navigation RViz window",
            ),
            DeclareLaunchArgument(
                "slam",
                default_value="False",
                description="Run slam_toolbox instead of map-based localization",
            ),
            DeclareLaunchArgument(
                "localization_mode",
                default_value="static",
                choices=["static", "gicp"],
                description="Map->odom source; static is the simulation default",
            ),
            sim,
            # Nav2 activates costmaps against odom->base; give the simulator,
            # robot_state_publisher and the sensor_scan_generation fallback TF
            # time to establish that tree before lifecycle activation starts.
            TimerAction(period=15.0, actions=[nav]),
        ]
    )
