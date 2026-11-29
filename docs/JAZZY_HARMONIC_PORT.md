# rmu_gazebo_simulator：Humble/Fortress → Jazzy/Harmonic 移植记录

本文记录把上游 `rmu_gazebo_simulator` 及其源码依赖从 **ROS 2 Humble + Ignition Fortress**
移植到 **ROS 2 Jazzy + Gazebo Harmonic** 的完整过程，以及在同一次工作中接入
**RMUL 2027 3v3 场地**的改动。目标环境是工作站的单容器 `ros`（`ros-workstation:jazzy`，
`gz-sim 8.15`、`gz-transport 13`、`gz-msgs 10`），不是上游的 Docker 镜像。

---

## 1. 结论

- 上游代码不是“改几个包名就能跑”：Fortress 与 Harmonic 在系统插件名、消息类型、
  CMake 目标、环境变量、GUI 配置和物理引擎能力上都有不兼容。
- 所有改动的依赖已 fork 到 `xrh0905`，分支 `jazzy-harmonic`；主仓库
  `dependencies.repos` 固定到移植后的 commit，导入后不需要手打补丁。
- 场地、ROI、出生点都复用已有资产：`rmul_2027_field` 的官方 STEP 模型与
  `scenario.json`，`rmul_2027_zones` 的 `zones.yaml`。
- 当前验证范围：全量构建、无头启动、GUI 启动、双机器人、雷达/IMU、底盘速度控制、
  ROI marker、GUI 截图。3v3 裁判逻辑不在范围内。

## 2. 依赖矩阵

| 包 | 用途 | 上游 | 移植 fork / 分支 | 移植 commit |
|---|---|---|---|---|
| `rmu_gazebo_simulator` | 仿真主包、launch、世界、桥接 | `SMBU-PolarBear-Robotics-Team/rmu_gazebo_simulator` | `xrh0905/rmu_gazebo_simulator` `main` | 本仓库提交 |
| `sdformat_tools` | `XMLMacro4sdf`、SDF→URDF | `gezp/sdformat_tools` | `xrh0905/sdformat_tools` `jazzy-harmonic` | `9e0748b` |
| `rmoss_interfaces` | 控制/裁判消息 | `SMBU-PolarBear-Robotics-Team/rmoss_interfaces` | 未改动，直接使用上游 | `424f50c` |
| `rmoss_core` | `rmoss_base`、`rmoss_cam`、弹道、工具 | `SMBU-PolarBear-Robotics-Team/rmoss_core` | `xrh0905/rmoss_core` `jazzy-harmonic` | `0117472` |
| `rmoss_gazebo` | `rmoss_gz_base`、`bridge`、`cam`、`plugins` | `SMBU-PolarBear-Robotics-Team/rmoss_gazebo` | `xrh0905/rmoss_gazebo` `jazzy-harmonic` | `0f685e5` |
| `rmoss_gz_resources` | 机器人/弹丸/模块 SDF 资源 | `SMBU-PolarBear-Robotics-Team/rmoss_gz_resources` | `xrh0905/rmoss_gz_resources` `jazzy-harmonic` | `a9219a7` |
| `pb2025_robot_description` | 哨兵 xmacro、传感器模型 | `SMBU-PolarBear-Robotics-Team/pb2025_robot_description` | `xrh0905/pb2025_robot_description` `jazzy-harmonic` | `6ef29fb` |

`rmul_2027_field` 与 `rmul_2027_zones` 是本地源码包，不在 `dependencies.repos` 中。

## 3. 通用迁移映射

| 类别 | Fortress / Humble | Harmonic / Jazzy |
|---|---|---|
| CMake 包名 | `ignition-transport11`、`ignition-msgs8`、`ignition-gazebo6` | `gz-transport13`、`gz-msgs10`、`gz-sim8` |
| CMake 目标 | `ignition-msgs8::core`、`ignition-transport11::core` | `gz-msgs10::core`、`gz-transport13::core`、`gz-sim8::gz-sim8` |
| C++ 命名空间 | `ignition::transport`、`ignition::msgs`、`ignition::gazebo`、`ignition::math` | `gz::transport`、`gz::msgs`、`gz::sim`、`gz::math` |
| 头文件 | `<ignition/transport/Node.hh>`、`<ignition/gazebo/System.hh>` | `<gz/transport/Node.hh>`、`<gz/sim/System.hh>` |
| 插件注册宏 | `IGNITION_ADD_PLUGIN`、`IGNITION_ADD_PLUGIN_ALIAS` | `GZ_ADD_PLUGIN`、`GZ_ADD_PLUGIN_ALIAS` |
| 导出宏 | `IGNITION_GAZEBO_VISIBLE` | `GZ_SIM_VISIBLE` |
| 内置系统插件 | `libignition-gazebo-physics-system.so` / `ignition::gazebo::systems::Physics` | `gz-sim-physics-system` / `gz::sim::systems::Physics` |
| 资源环境变量 | `IGN_GAZEBO_RESOURCE_PATH`、`IGN_GAZEBO_SYSTEM_PLUGIN_PATH`、`IGN_FILE_PATH` | `GZ_SIM_RESOURCE_PATH`、`GZ_SIM_SYSTEM_PLUGIN_PATH` |
| 桥接消息类型 | `ignition.msgs.*` | `gz.msgs.*` |
| CLI | `ign service` | `gz service` |
| GUI 配置 | `<ignition-gui>` | `<gz-gui>` |
| SDF 传感器帧 | `<ignition_frame_id>` | `<gz_frame_id>`（SDFormat 会告警“未定义元素”，但可用） |
| 物理引擎 | DART（默认） | DART 不支持 SDF mesh 碰撞 → `gz-physics-bullet-featherstone-plugin` |

这些替换用批量正则完成，然后靠编译错误逐个补齐“编译能过但运行不对”的部分。

## 4. 各仓库改动

### 4.1 `rmoss_gazebo`

这是改动量最大的依赖（43 个文件）。

**构建系统**
- 四个包（`rmoss_gz_base`、`rmoss_gz_bridge`、`rmoss_gz_cam`、`rmoss_gz_plugins`）的
  `CMakeLists.txt` 改为 `gz-transport13` / `gz-msgs10` / `gz-sim8`。
- 自定义插件链接 `gz-sim8::gz-sim8`，不再链接 `ignition-gazebo6`。
- 清理 `message(STATUS "Compiling against Ignition Fortress")` 等过期文案。

**消息头**
- Harmonic 的 gz-msgs 头文件不再通过其他头间接暴露。为所有实际使用的消息补显式
  `.pb.h`：
  - `gz::msgs::Twist`、`Odometry`、`Int32`、`Double`、`IMU`、`Model`、`Image`、
    `CameraInfo`、`Pose`、`Pose_V`。
- 这个修复解决了 `‘Twist’ is not a member of ‘gz::msgs’` 以及
  `SubscriptionHandler<T> T=int` 一类的模板报错。

**`rmoss_gz_plugins`**
- `MecanumDrive2`、`ProjectileShooter`、`LightBarController` 改为
  `gz::sim::systems` 命名空间与 `GZ_ADD_PLUGIN`。
- `MecanumDrive2` 删除未使用的 `chassisPose - initPose`（gz-math7 中 `Pose3::operator-`
  已弃用），避免弃用告警。
- `LightBarController` 重写材质更新逻辑，见第 6 节。
- 测试世界与测试脚本的插件名同步改为 `gz-sim-*` / `gz::sim::systems::*`。

**`rmoss_gz_base`**
- 所有 gz 模块的 `subscribe` / `advertise` 改为 gz-transport13。
- 关节电机、云台、射击、灯条、里程计的消息类型保持语义不变；仅命名空间与头文件迁移。
- `rmoss_gz_base` 仍通过 gz topic 控制插件：`/<robot>/cmd_vel`、
  `/model/<robot>/joint/<joint>/cmd_vel`、`/<robot>/color/set_state`。

**`rmoss_gz_bridge`**
- `pose_bridge` / `rfid_bridge` 改用 `gz::transport::Node` 与 `gz::msgs::Pose*`。
- `ros_gz_bridge::convert_gz_to_ros` 的调用在 Jazzy 下仍可用；补 `pose.pb.h` /
  `pose_v.pb.h`。

**`rmoss_gz_cam`**
- 补 `image.pb.h` / `camera_info.pb.h`。
- 修复两个运行期问题：
  1. 默认 `use_image_transport_camera_publisher=false` 时 `cam_pub_` 为空，
     回调却先解引用 `cam_pub_`，首帧即崩溃。改为按模式分别检查 `img_pub_` /
     `cam_pub_`。
  2. 构造时用栈上的 `std::promise` 引用捕获，5 秒超时后回调仍可能访问已销毁对象。
     改为 `shared_ptr<promise>` + `std::once_flag`。

**环境变量**
- `env-hooks/gazebo.dsv.in`：`IGN_GAZEBO_SYSTEM_PLUGIN_PATH` →
  `GZ_SIM_SYSTEM_PLUGIN_PATH`。

### 4.2 `rmoss_gz_resources`

- 环境钩子改用 `GZ_SIM_RESOURCE_PATH`。
- `rm25_example_robot`、`rmua19_standard_robot` 的 `model.sdf` 与 `.xmacro` 中：
  - `ignition-gazebo-*` → `gz-sim-*`
  - `ignition::gazebo::systems::*` → `gz::sim::systems::*`
- 裁判系统测试世界（`test/rm21_referee_system.sdf`、`rm22_referee_system.sdf`）
  同步改插件名。

### 4.3 `pb2025_robot_description`

- 环境钩子改用 `GZ_SIM_RESOURCE_PATH`。
- `launch/robot_description_launch.py` 从 `xmacro.xmacro4sdf` 改为
  `sdformat_tools.xmacro4sdf.XMLMacro4sdf`，原因见第 6 节。
- `simulation_robot.sdf.xmacro`、`pb2025_sentry_robot.sdf.xmacro`：
  - `ignition-gazebo-joint-*` → `gz-sim-joint-*`
  - `ignition::gazebo::systems::*` → `gz::sim::systems::*`
- `mid360` / `rplidar_a2` 的 `.sdf` 与 `.xmacro`：
  - `<ignition_frame_id>` → `<gz_frame_id>`。
  - `<noise>` 从 `<sensor>` 子元素移动到 `<ray>` 内部。SDFormat 1.7 不认识
    sensor 级的 `<noise>`，原先只是被“复制为未知元素”，Harmonic 下会告警且不生效。
- `industrial_camera` 的 `<optical_frame_id>` 保持原样（SDFormat 接受）。

### 4.4 `rmoss_core`

- `rmoss_cam` 的两个源文件把 `cv_bridge/cv_bridge.h` 改为
  `cv_bridge/cv_bridge.hpp`（Jazzy 的 vision_opencv 已移除 `.h` 头）。
- 其他子包（`rmoss_util`、`rmoss_base`、`rmoss_projectile_motion`）不需要改。

### 4.5 `sdformat_tools`

- `sdf_util.py`：
  - 原实现只在模块导入时读取 `IGN_GAZEBO_RESOURCE_PATH` / `GAZEBO_MODEL_PATH`。
    移植后资源路径是 `GZ_SIM_RESOURCE_PATH`，且 launch 可能在导入后才设置环境变量。
  - 改为 `resource_paths()` 每次调用时惰性读取，并去重
    `GZ_SIM_RESOURCE_PATH`、`IGN_GAZEBO_RESOURCE_PATH`、`GAZEBO_MODEL_PATH`。
- `sdf2urdf.py`：
  - `model://` 无法解析时不再静默生成 `file://` 空路径，而是抛出异常并提示检查
    `GZ_SIM_RESOURCE_PATH`。

### 4.6 `rmu_gazebo_simulator`

**launch**

- `gazebo.launch.py` 重写为 `OpaqueFunction`：
  - `gz_version: "8"`。
  - 新增 `headless`：`-s --headless-rendering -r`。
  - 所有世界使用
    `--physics-engine gz-physics-bullet-featherstone-plugin`。
  - 对 world 路径做 `shlex.quote`，避免空格。
- `spawn_robots.launch.py`：
  - `xmacro` 导入改为 `sdformat_tools` 的实现。
  - 删除 `/world/default/level/set_performer` 调用（世界没有 `<level>`/`<performer>`，
    该服务不存在，只会超时报错）。
- `referee_system.launch.py`：桥接类型 `ignition.msgs.*` → `gz.msgs.*`。
- `bringup_sim.launch.py`：
  - 默认世界 `rmul_2027`。
  - 新增 `headless`、`zones_rviz` 参数。
  - rmul_2027 时生成 ROI 模型并把 `rmul_2027_field/models`、缓存目录加入
    `GZ_SIM_RESOURCE_PATH`。
  - 启动 `rmul_2027_zones` 节点，发布 markers/catalog。
- `scripts/referee_system/simple_competition_1v1.py`：补 `#!/usr/bin/env python3`
  （CMake `install(PROGRAMS)` 直接 exec，没有 shebang 会 `Exec format error`）。
- `scripts/follow.sh`：`ign service` → `gz service`。

**配置 / 资源**

- `config/gz_world.yaml`：默认 `world: "rmul_2027"`，新增红蓝出生点。
- `config/ros_gz_bridge.yaml`：`ignition.msgs.*` → `gz.msgs.*`。
- `env-hooks/gazebo.dsv.in`：`IGN_*` → `GZ_SIM_*`，删除重复的 `IGN_FILE_PATH`。
- `resource/ign/gui.config`：`<ignition-gui>` → `<gz-gui>`。
- `resource/worlds/*.sdf`：内置插件文件名/类名改为 `gz-sim-*` / `gz::sim::systems::*`。
- 2024 世界的 `<render_engine>ogre</render_engine>` 保留（Harmonic 会回退到 ogre2）；
  2025/2027 使用 `ogre2`。

## 5. RMUL 2027 集成

### 5.1 世界与几何

`resource/worlds/rmul_2027_world.sdf`：

- 世界名 `default`，与 `ros_gz_bridge.yaml`、`/world/default/...` 主题一致。
- `<include><uri>model://rmul_2027</uri>`：来自 `rmul_2027_field` 的官方 STEP 三角化模型
  （`step_textured.dae`），坐标原点为内场西南角，`+x` 东、`+y` 北。
- `<include><uri>model://rmul_2027_zones</uri>`：启动时生成的 ROI 视觉模型。

### 5.2 出生点

`config/gz_world.yaml` 的 `rmul_2027`：

- 红方 `red_standard_robot1`：`(1.25, 6.75, 0.28, yaw 0)`，与
  `rmul_2027_field/maps/rmul_2027/scenario.json` 的 `spawn` 一致。
- 蓝方 `blue_standard_robot1`：点对称 `(10.75, 1.25, 0.28, yaw π)`。

### 5.3 ROI 叠层

`launch/zones_overlay.py`：

- 读取 `rmul_2027_zones/config/zones.yaml`（唯一数据源）。
- 跳过 `type: field` 的整场多边形，其余 13 个 zone 生成 `<polyline>` 扁平视觉，
  放在各自的 `render_z`；颜色按类型和红/蓝方着色。
- 输出 `~/.ros/rmu_gazebo_simulator/rmul_2027_zones/model.{sdf,config}`。
- 模型名 `rmul_2027_zones`，世界通过 `model://rmul_2027_zones` 引用。
- 同时启动 zones 节点，ROS 侧发布 `/rmul_2027_zones/markers`（14 个 zone，
  LINE_STRIP + TEXT，共 28 条）和 `/rmul_2027_zones/catalog`。

### 5.4 物理引擎

DART 对 SDF mesh 碰撞的实现：

```text
Mesh construction from an SDF has not been implemented yet for dartsim.
Use AttachMeshShapeFeature to use mesh shapes.
```

`rmul_2027_world.sdf` 的场地只有一个 STEP 网格碰撞体，没有独立地面；DART 下碰撞体
创建失败，机器人会直接下落。因此所有 RMU 世界改用
`gz-physics-bullet-featherstone-plugin`。验证结果：红蓝机器人稳定停在 `z≈0.088 m`，
底盘速度控制可用。

## 6. 关键故障与修复

| 现象 | 根因 | 修复 |
|---|---|---|
| 启动时 `not find xmacro_include uri：model://rplidar_a2/...` | launch 用 pip `xmacro.xmacro4sdf`，它只读 `IGN_GAZEBO_RESOURCE_PATH` / `GAZEBO_MODEL_PATH` | 改用 `sdformat_tools.xmacro4sdf`，其解析器读 `GZ_SIM_RESOURCE_PATH` |
| Gazebo 在 `SceneManager::CreateVisual` 段错误，日志 `Another item already exists with name: red_standard_robot1::armor_0::light_bar_visual` | Fortress 版 `LightBarController` 先 `RequestRemoveEntity` 再重建同名 visual；Harmonic 渲染器在删除完成前又创建同名对象 | 不再删除/重建；状态变化时给现有 visual 写 `components::VisualCmd`（`gz::msgs::Visual` 携带 `convert<msgs::Material>`），这是 gz-sim8 更新在线材质的路径 |
| 机器人穿过场地/持续下落 | DART 无法从 mesh 建碰撞 | 所有世界启用 bullet-featherstone |
| `simple_competition_1v1.py` `Exec format error` | 脚本无 shebang，`install(PROGRAMS)` 后直接 exec | 补 `#!/usr/bin/env python3` |
| 每个机器人 2 秒超时 | 世界没有 levels，`/world/default/level/set_performer` 服务不存在 | 删除该调用；代价是 RFID/performer 路径不可用（本就不完整） |
| `rmoss_gz_cam` 首帧崩溃 | 非 CameraPublisher 模式下 `cam_pub_` 为空仍被解引用 | 按模式分别检查 publisher |
| xmacro 解析不到仅在 launch 时加入的模型路径 | `sdformat_tools` 在 import 时快照环境变量 | 改为运行时读取 |
| `cv_bridge/cv_bridge.h: No such file` | Jazzy 的 vision_opencv 只提供 `.hpp` | 改 include |
| 大量 `‘Twist’ is not a member of ‘gz::msgs’` / 模板 `T=int` | gz-msgs10 不再间接包含消息头 | 每个模块显式 include 对应 `.pb.h` |

## 7. 验证

环境：容器 `ros`，`ROS_DISTRO=jazzy`，`gz sim 8.15.0`，bullet-featherstone。

```bash
# 1. 全量构建
cd /workspace && colcon build --symlink-install
# 结果：17 packages finished

# 2. 无头启动
ros2 launch rmu_gazebo_simulator bringup_sim.launch.py headless:=true
gz model --list
# rmul_2027 / rmul_2027_zones / red_standard_robot1 / blue_standard_robot1

# 3. ROI
ros2 topic echo --once /rmul_2027_zones/markers   # 14 zones / 28 markers

# 4. 传感器
ros2 topic hz /red_standard_robot1/rplidar_a2/scan # ~1.9 Hz（实时负载）
ros2 topic hz /red_standard_robot1/livox/imu       # ~27 Hz

# 5. 底盘
ros2 topic pub -r 10 /red_standard_robot1/cmd_vel \
  geometry_msgs/msg/Twist "{linear: {x: 0.3}}"
gz model -m red_standard_robot1 -p                 # x 1.07 -> 2.21 m

# 6. GUI
ros2 launch rmu_gazebo_simulator bringup_sim.launch.py
# 截图：/gui/screenshot 服务，见工作站仓库 `docs/screenshot.md`
```

镜像层面：

- `Dockerfile` 增加 `ros-${ROS_DISTRO}-camera-info-manager`（`rmoss_cam` 构建依赖）
  与 `xmacro==1.2.1`（运行期 xmacro 展开）。
- `make rebuild` 后新容器内 `python3 -c "import xmacro"` 与
  `ros2 pkg prefix camera_info_manager` 均通过；再跑一次 headless + GUI 验证。

## 8. 已知限制

- 上游裁判系统是 **1v1**，硬编码 `red_standard_robot1` / `blue_standard_robot1`；
  3v3 裁判、控制度、占领进度、回血、RFID 触发未实现。
- 删除 `set_performer` 后，机器人不是 performer，`rfid_bridge` 的供货触发路径不可用。
- `rfid_bridge` 只处理 `red_supplier`，且不区分进入/离开状态；这是上游逻辑，未改。
- `rmoss_gz_cam` 已修复崩溃，但 bringup 不使用它；图像当前由 `parameter_bridge` 转发。
- 其它世界（2024/2025）也只做了插件/引擎迁移，未逐个回归导航或裁判流程。
- GUI 截图在 WSLg 下不能用 `scrot`/`xwd`（Weston 合成导致全黑），使用
  `/gui/screenshot` 服务。
- 2024 世界的 `ogre` 渲染引擎在 Jazzy 下可能不存在，gz-sim 会回退到 `ogre2`。

## 9. 升级与维护

1. 先更新上游 pin，在 `xrh0905` 的 fork 的 `jazzy-harmonic` 分支上 rebase/重新应用移植：
   - 通用替换见第 3 节；
   - 重点检查 `rmoss_gz_plugins` 的插件名、`rmoss_gz_base` 的消息头、
     `LightBarController` 的 `VisualCmd`、`pb2025_robot_description` 的传感器 SDF。
2. 更新 `rmu_gazebo_simulator/dependencies.repos` 的 commit；`rmoss_interfaces` 若上游有更新
   也同步 pin。
3. 重新构建并至少运行第 7 节的 1–6 项。
4. 不要把 `jazzy-harmonic` 分支强推到上游；上游仍以 Humble/Fortress 为目标。
