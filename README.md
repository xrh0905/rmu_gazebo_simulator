# rmu_gazebo_simulator

## 1. Introduction

rmu_gazebo_simulator 是基于 Gazebo Harmonic 的仿真环境，为 RoboMaster University 中的机器人算法开发提供仿真环境，方便测试 AI 算法，加快开发效率。本仓库已从上游的 Humble / Ignition Fortress 移植到 ROS 2 Jazzy / Gazebo Harmonic；6 个源码依赖中的 5 个已 fork 到 `xrh0905` 的 `jazzy-harmonic` 分支，`dependencies.repos` 固定到移植后的 commit。逐项改动见 [`docs/JAZZY_HARMONIC_PORT.md`](docs/JAZZY_HARMONIC_PORT.md)。

目前 rmu_gazebo_simulator 提供以下功能：

- rmul_2024, rmuc_2024, rmul_2025, rmuc_2025, rmul_2027 仿真世界模型

- 网页端局域网联机对战

- 机器人底盘、云台、射击控制

| rmul_2024 | rmuc_2024 |
|:-----------------:|:--------------:|
|![spin_nav.gif](https://raw.githubusercontent.com/LihanChen2004/picx-images-hosting/master/spin_nav.1ove3nw63o.gif)|![rmuc_fly.gif](https://raw.githubusercontent.com/LihanChen2004/picx-images-hosting/master/rmuc_fly_image.1aoyoashvj.gif)|

## 2. Quick Start

### 2.1 Prerequisites

- Ubuntu 24.04
- ROS 2 [Jazzy](https://docs.ros.org/en/jazzy/Installation/Ubuntu-Install-Debs.html)
- Gazebo [Harmonic](https://gazebosim.org/docs/harmonic/install_ubuntu/)（`gz-sim8`、`gz-transport13`、`gz-msgs10`）
- `ros_gz_sim` / `ros_gz_bridge`（`ros-jazzy-ros-gz`）
- Python 3.12、`python3-vcstool`
- `xmacro==1.2.1`（`sdformat_tools` 的 `XMLMacro4sdf` 依赖，运行期生成机器人 SDF 时导入）

本工作站把这些依赖装在常驻 `ros` 容器里，构建与运行都在容器内进行；容器形态见 [`docs/architecture.md`](../../docs/architecture.md)。

### 2.2 Import Dependencies

`dependencies.repos` 固定了 6 个源码依赖的 commit。其中 `sdformat_tools`、`rmoss_core`、`rmoss_gazebo`、`rmoss_gz_resources`、`pb2025_robot_description` 指向 `xrh0905` 的移植 fork（`jazzy-harmonic` 分支），`rmoss_interfaces` 未改动、仍指向上游。在 workspace 内导入（`rmu_gazebo_simulator` 自身也需先位于 `src/`）：

```bash
cd workspace/src
git clone https://github.com/xrh0905/rmu_gazebo_simulator.git rmu_gazebo_simulator
vcs import . < rmu_gazebo_simulator/dependencies.repos
```

导入的包：`sdformat_tools`、`rmoss_interfaces`、`rmoss_core`、`rmoss_gazebo`、`rmoss_gz_resources`、`pb2025_robot_description`；导入后无需再手工打补丁。`rmul_2027` 世界还依赖 `src/rmul_2027_field` 与 `src/rmul_2027_zones`（本地源码包，不在 `dependencies.repos` 中）。

安装 Python 依赖：

```bash
pip3 install --break-system-packages "xmacro==1.2.1"
```

### 2.3 Build

```bash
cd workspace
rosdep install -r --from-paths src --ignore-src --rosdistro $ROS_DISTRO -y
colcon build --symlink-install
```

### 2.4 Running

```sh
source install/setup.bash
ros2 launch rmu_gazebo_simulator bringup_sim.launch.py
```

> [!NOTE]
> **注意：需要点击 Gazebo 左下角橙红色的 `启动` 按钮**

启动参数：

| 参数 | 默认 | 作用 |
|---|---|---|
| `headless` | `false` | `true` 时以 `gz sim -s --headless-rendering -r` 启动，无 GUI 窗口，适合远端/CI 运行 |
| `zones_rviz` | `false` | `true` 时额外启动 RViz 显示 RMUL 2027 zone markers；仅 `rmul_2027` 世界生效 |

```sh
# 无头运行
ros2 launch rmu_gazebo_simulator bringup_sim.launch.py headless:=true

# 带 zone 可视化
ros2 launch rmu_gazebo_simulator bringup_sim.launch.py zones_rviz:=true
```

#### 2.4.1 Test Commands

控制机器人移动

```sh
ros2 run rmoss_gz_base test_chassis_cmd.py --ros-args -r __ns:=/red_standard_robot1/robot_base -p v:=0.3 -p w:=0.3
#根据提示进行输入，支持平移与自旋
```

机器人云台

```sh
ros2 run rmoss_gz_base test_gimbal_cmd.py --ros-args -r __ns:=/red_standard_robot1/robot_base
#根据提示进行输入，支持绝对角度控制
```

机器人射击

```sh
ros2 run rmoss_gz_base test_shoot_cmd.py --ros-args -r __ns:=/red_standard_robot1/robot_base
#根据提示进行输入
```

#### 2.4.2 网页端控制

支持局域网内联机操作，只需要将 localhost 改为主机 ip 即可。

操作手端

<http://localhost:5000/>

```sh
python3 src/rmu_gazebo_simulator/rmu_gazebo_simulator/scripts/player_web/main_no_vision.py
```

裁判系统端

<http://localhost:2350/>

```sh
python3 src/rmu_gazebo_simulator/rmu_gazebo_simulator/scripts/referee_web/main.py
```

裁判逻辑当前只有 1v1：`scripts/referee_system/simple_competition_1v1.py` 把机器人写死为 `red_standard_robot1` 与 `blue_standard_robot1`。3v3 裁判逻辑尚未实现；`rmul_2027` 世界的场地是 3v3 场地，但裁判仍按这 1v1 的固定机器人名运行。

#### 2.4.3 切换仿真世界

修改 [gz_world.yaml](./rmu_gazebo_simulator/config/gz_world.yaml) 中的 `world`。当前可选: `rmul_2024`, `rmuc_2024`, `rmul_2025`, `rmuc_2025`, `rmul_2027`。

## 3. RMUL 2027

### 3.1 世界与场地模型

`gz_world.yaml` 的默认值为 `rmul_2027`，启动时加载 [rmul_2027_world.sdf](./rmu_gazebo_simulator/resource/worlds/rmul_2027_world.sdf)。该世界包含：

- `model://rmul_2027`：来自 `src/rmul_2027_field` 的官方 STEP 几何模型（`docs/source_cad/RMUL2027_3V3_V1.0.0.stp` 导出的网格），静态放置于原点。
- `model://rmul_2027_zones`：启动时生成的 ROI 可视化叠加层（见 3.3）。

坐标约定：内场西南角为原点 `(0,0)`，`+x` 向东、`+y` 向北，内场尺寸 12 m × 8 m。`rmul_2027_field` 通过 `GZ_SIM_RESOURCE_PATH` 暴露给 Gazebo。

### 3.2 初始位姿

位姿定义在 `gz_world.yaml` 的 `rmul_2027` 段，z 均为 0.28：

| 机器人 | x | y | yaw | 来源 |
|---|---|---|---|---|
| `red_standard_robot1` | 1.25 | 6.75 | 0 | `rmul_2027_field/maps/rmul_2027/scenario.json` |
| `blue_standard_robot1` | 10.75 | 1.25 | π | 红方位姿的点对称副本 `(12 - x, 8 - y)` |

### 3.3 ROI zone 叠加层

`rmul_2027_zones/config/zones.yaml` 是 zone 的唯一来源（共 14 个 zone）。`bringup_sim.launch.py` 在 Gazebo 启动前调用 `launch/zones_overlay.py`，把其中非 `field` 类型的 13 个 zone 渲染为静态 polyline 模型，写入：

```text
~/.ros/rmu_gazebo_simulator/rmul_2027_zones/
```

该缓存目录被加入 `GZ_SIM_RESOURCE_PATH`，世界通过 `model://rmul_2027_zones` 引用。修改 `zones.yaml` 后重新 launch 即可生效；叠加层只做可视化，不参与物理。

同时 `rmul_2027_zones` 的节点发布 `map` 帧的 MarkerArray 到 `/rmul_2027_zones/markers`，`zones_rviz:=true` 时由 RViz 订阅显示。

### 3.4 物理引擎

`launch/gazebo.launch.py` 固定传入：

```text
--physics-engine gz-physics-bullet-featherstone-plugin
```

原因：`rmu` 系列的场地世界是单一 mesh 模型且没有地面平面，gz-sim 默认的 DART 无法用 mesh 几何构建碰撞体，机器人会直接穿过场地。Bullet Featherstone 支持 mesh 碰撞，所有场地世界都使用它。

## 配套导航仿真仓库

- 2025 SMBU PolarBear Sentry Navigation

    [pb2025_sentry_nav](https://github.com/SMBU-PolarBear-Robotics-Team/pb2025_sentry_nav.git)

    ![cmu_nav_v1_0](https://raw.githubusercontent.com/LihanChen2004/picx-images-hosting/master/spin_nav.1ove3nw63o.gif)

## 维护者及开源许可证

Maintainer: Lihan Chen, <lihanchen2004@163.com>

rmu_gazebo_simulator is provided under Apache License 2.0.
