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
import sys

import yaml
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import (
    DeclareLaunchArgument,
    IncludeLaunchDescription,
    SetEnvironmentVariable,
)
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from zones_overlay import write_zones_model  # noqa: E402


def rmul_2027_resource_path():
    """Generate the ROI overlay model and build the Gazebo resource path."""
    zones_share = get_package_share_directory("rmul_2027_zones")
    field_share = get_package_share_directory("rmul_2027_field")
    cache_root = os.path.join(
        os.path.expanduser("~"), ".ros", "rmu_gazebo_simulator"
    )
    model_dir = write_zones_model(
        os.path.join(zones_share, "config", "zones.yaml"), cache_root
    )
    resources = [os.path.dirname(model_dir), os.path.join(field_share, "models")]
    current = os.environ.get("GZ_SIM_RESOURCE_PATH")
    if current:
        resources.append(current)
    return os.pathsep.join(resources)


def generate_launch_description():
    pkg_simulator = get_package_share_directory("rmu_gazebo_simulator")

    gz_world_path = os.path.join(pkg_simulator, "config", "gz_world.yaml")
    with open(gz_world_path) as file:
        config = yaml.safe_load(file)
        selected_world = config.get("world")

    world_sdf_path = os.path.join(
        pkg_simulator, "resource", "worlds", f"{selected_world}_world.sdf"
    )
    ign_config_path = os.path.join(pkg_simulator, "resource", "ign", "gui.config")

    ld = LaunchDescription()

    ld.add_action(
        DeclareLaunchArgument(
            "headless",
            default_value="false",
            description="Run Gazebo without a GUI window",
        )
    )

    ld.add_action(
        DeclareLaunchArgument(
            "zones_rviz",
            default_value="false",
            description="Start RViz with the RMUL 2027 zone markers (rmul_2027 only)",
        )
    )

    if selected_world == "rmul_2027":
        ld.add_action(
            SetEnvironmentVariable(
                "GZ_SIM_RESOURCE_PATH", rmul_2027_resource_path()
            )
        )

    gazebo_launch = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(pkg_simulator, "launch", "gazebo.launch.py")
        ),
        launch_arguments={
            "world_sdf_path": world_sdf_path,
            "ign_config_path": ign_config_path,
            "headless": LaunchConfiguration("headless"),
        }.items(),
    )

    spawn_robots_launch = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(pkg_simulator, "launch", "spawn_robots.launch.py")
        ),
        launch_arguments={
            "gz_world_path": gz_world_path,
            "world": selected_world,
        }.items(),
    )

    referee_system_launch = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(pkg_simulator, "launch", "referee_system.launch.py")
        )
    )

    ld.add_action(gazebo_launch)
    ld.add_action(spawn_robots_launch)
    ld.add_action(referee_system_launch)

    if selected_world == "rmul_2027":
        zones_launch = IncludeLaunchDescription(
            PythonLaunchDescriptionSource(
                os.path.join(
                    get_package_share_directory("rmul_2027_zones"),
                    "launch",
                    "zones.launch.py",
                )
            ),
            launch_arguments={
                "rviz": LaunchConfiguration("zones_rviz"),
                "use_sim_time": "true",
            }.items(),
        )
        ld.add_action(zones_launch)

    return ld
