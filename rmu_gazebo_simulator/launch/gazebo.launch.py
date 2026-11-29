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

import os
import shlex

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import (
    DeclareLaunchArgument,
    IncludeLaunchDescription,
    OpaqueFunction,
)
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node

# DART (the gz-sim default) cannot build collision shapes from mesh SDF
# geometry. Every rmu field world is a single mesh model with no ground plane,
# so all of them need a mesh-capable engine.
MESH_COLLISION_ENGINE = "gz-physics-bullet-featherstone-plugin"


def launch_gz(context):
    world_sdf_path = LaunchConfiguration("world_sdf_path").perform(context)
    ign_config_path = LaunchConfiguration("ign_config_path").perform(context)
    headless = LaunchConfiguration("headless").perform(context).lower() in (
        "1",
        "true",
    )

    # -r starts the simulation immediately in both GUI and headless modes.
    gz_args = ["-r"]
    if headless:
        gz_args += ["-s", "--headless-rendering"]
    gz_args += ["--physics-engine", MESH_COLLISION_ENGINE]
    gz_args.append(world_sdf_path)
    if not headless:
        gz_args += ["--gui-config", ign_config_path]

    gazebo = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(
                get_package_share_directory("ros_gz_sim"), "launch", "gz_sim.launch.py"
            )
        ),
        launch_arguments={
            "gz_version": "8",
            "gz_args": " ".join(shlex.quote(arg) for arg in gz_args),
        }.items(),
    )

    robot_ign_bridge = Node(
        package="ros_gz_bridge",
        executable="parameter_bridge",
        arguments=[
            "/clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock",
        ],
    )

    return [gazebo, robot_ign_bridge]


def generate_launch_description():
    pkg_simulator = get_package_share_directory("rmu_gazebo_simulator")

    return LaunchDescription(
        [
            DeclareLaunchArgument(
                "world_sdf_path",
                default_value=os.path.join(
                    pkg_simulator, "resource", "worlds", "rmul_2024_world.sdf"
                ),
                description="Path to the world SDF file",
            ),
            DeclareLaunchArgument(
                "ign_config_path",
                default_value=os.path.join(
                    pkg_simulator, "resource", "ign", "gui.config"
                ),
                description="Path to the Gazebo GUI configuration file",
            ),
            DeclareLaunchArgument(
                "headless",
                default_value="false",
                description="Run the Gazebo server without a GUI window",
            ),
            OpaqueFunction(function=launch_gz),
        ]
    )
