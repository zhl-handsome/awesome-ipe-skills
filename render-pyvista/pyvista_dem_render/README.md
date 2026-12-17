# pyvista-dem-render

用 PyVista / VTK 对 DEM（离散元）计算结果做高质量、可复现的科学可视化，一键生成 **MP4 + GIF** 动画。

面向 DEMMS 及其他 DEM 结果后处理，通用、模块化、参数可配置。核心特性：

- **真实半径渲染**：颗粒直径 = `2 × radius × radius_scale`（世界坐标），不是固定像素点大小。
  - 默认 `gaussian` 模式：`vtkPointGaussianMapper` + `scale_array=radius`，百万级颗粒也能高效渲染（ParaView Point Gaussian 风格）。
  - 可选 `sphere` 模式：真实球体 glyph，高质量但较慢。
- **默认着色**：速度模长 `|velocity|`，`jet` cmap，全动画 colorbar/clim 固定（不跳变）；colorbar 竖直放右下角。
- **稳定相机**：渲染前一次性确定全局 bounds / clim / 相机，动画过程不 reset、不抖。
- **壁面**：静态 / 动态（按 timestep 与粒子同步，`exact`/`nearest`/`hold_last`）。
- **运镜**：`fixed / orbit / pan / dolly / follow / keyframes` + 预设 `scientific / turntable / scientific_intro / cinematic`，关键帧用 `progress 0~1`（与 fps/stride 解耦），支持 `smoothstep/smootherstep/catmull_rom` 插值，默认锁定 +z 朝上。
- **离屏渲染**：Windows / Linux / WSL / 无显示器服务器均可。
- **可复现**：每次渲染自动保存 `render_config_used.yaml` 和 `render_log.txt`。

## 依赖

```text
pyvista >= 0.44   vtk >= 9.2   numpy   PyYAML
ffmpeg（需在 PATH，用于 MP4/GIF 编码）
```

```bash
pip install pyvista numpy pyyaml
# ffmpeg: conda install -c conda-forge ffmpeg  或  https://ffmpeg.org
```

## 快速开始

```bash
# 查看某个结果文件里有哪些字段
python tool/pyvista_dem_render/render_dem.py inspect output/particle_000100.vtk

# 最简渲染（自动识别 radius / velocity，默认 +x 视角、真实半径、速度着色）
python tool/pyvista_dem_render/render_dem.py \
    --particles "output-gpu-serial/particle-*.vtk" \
    --walls    "output-gpu-serial/wall-stl-*.stl" \
    --output render

# 用 YAML 配置（推荐，可复现）
python tool/pyvista_dem_render/render_dem.py --config tool/pyvista_dem_render/examples/render_config.yaml

# 速度矢量图（箭头=velocity，长度∝|v|，颜色=|v|）-> animation_vector.mp4/.gif
python tool/pyvista_dem_render/render_dem.py --config render_config.yaml --mode vector

# 颗粒轨迹图（id 跨帧连接，滑窗=Max Track Length）-> animation_trails.mp4/.gif + _static.png
python tool/pyvista_dem_render/render_dem.py --config render_config.yaml --mode trails
```

输出（默认 `render/` 目录）：

```text
animation.mp4              # H.264, 1920x1080, 30 fps（科学版，固定视角）
animation.gif              # 1280 宽, 15 fps, palette 优化；首帧=末帧（PPT 静止态显示最终结果）
render_config_used.yaml    # 本次实际使用的配置
render_log.txt             # 版本/参数/运行时间
```

## 命令行参数

```text
--config FILE            YAML 配置
--mode color|vector|trails   color=速度着色(默认) vector=速度矢量 trails=颗粒轨迹
--factor F               [vector] 箭头长度 = |v|*F（世界坐标）
--every N                [trails] 动画轨迹每 N 颗取 1（=Mask Points）
--static-every N         [trails] 静态总览每 N 颗取 1
--window N               [trails] 滑窗帧数（=Max Track Length）
--particles PATTERN      目录 / glob / 单文件
--walls PATTERN          可重复
--output DIR
--view +x|-x|+y|-y|+z|-z|isometric
--projection parallel|perspective
--scalar ARRAY           着色字段（默认 velocity -> 模长）
--radius-array NAME      显式 radius 数组
--constant-radius R      无 radius 字段时的统一半径
--radius-scale S         显示直径 = 2*radius*S
--render-mode gaussian|sphere
--cmap jet|turbo|viridis|...
--clim MIN MAX           手动 colorbar 范围
--resolution W H
--fps N
--start N --end N --stride N
--background white|black|transparent
--camera-mode fixed|orbit|pan|dolly|follow|keyframes
--preset scientific|turntable|scientific_intro|cinematic
--presentation           额外输出运镜版 *_presentation.mp4/.gif
--show-axes
--no-mp4 / --no-gif
```

## 默认视角约定

```
+z 屏幕向上      +y 屏幕向右      +x 朝向屏幕外（朝向观察者）
相机位于模型 +x，看向 -x；View Up = (0,0,1)
```

即从相机看向模型时：屏幕右侧 = +y，屏幕上方 = +z。默认 `parallel projection`（科研更稳定，无透视尺寸变化）。

## 半径渲染如何实现

`gaussian` 模式用 PyVista 的 `vtkPointGaussianMapper` 封装（默认 splat，ParaView Point Gaussian 风格的柔和高斯球）：

```python
actor = plotter.add_mesh(mesh, style="points_gaussian", scalars="__scalar__",
                         cmap=cmap, clim=clim,
                         emissive=False, render_points_as_spheres=True)
actor.mapper.scale_array = "radius"              # 每点按 radius 独立缩放
actor.mapper.scale_factor = radius_scale         # 直径 = 2*radius*radius_scale
```

已验证：radius `[0.1,0.2,0.4]` 渲染直径严格 `1:2:4`，且随 zoom 成比例（world-space，非屏幕像素）。这是本工具最重要的能力——不是固定 `point_size`。

**每帧更新要点**：`vtkPointGaussianMapper` 不支持 LUT 映射模式，PyVista 会在 `add_mesh` 时把颜色烘焙成 `__rgba__` 数组（direct 模式）；重指 `mapper.dataset` 或原地改标量都不会让颜色重新解析（`set_scalars` 也救不了重指的情况）。因此动画每帧都是 `remove_actor` + 重新 `add_mesh`（clim/cmap 固定，仍 O(N)）。

## YAML 配置

完整示例见 `examples/render_config.yaml`。要点：

```yaml
mode: color                  # color | vector | trails

particles:
  pattern: "output-gpu-serial/particle-*.vtk"
  radius_array: auto      # auto | 数组名
  radius_scale: 1.0
  render_mode: gaussian   # gaussian | sphere

vector:                      # --mode vector 专用
  factor: 0.075            # 箭头长度 = |v|*factor

trails:                      # --mode trails 专用（需 id 数组）
  every: 5                 # 动画轨迹每 N 颗取 1
  static_every: 10         # 静态总览每 N 颗取 1
  window: 30               # 滑窗帧数 (=Max Track Length)

walls:
  - pattern: "output-gpu-serial/wall_box.stl"      # 静态
  - pattern: "output-gpu-serial/wall_moving_*.stl" # 动态, 按 timestep 配对
    dynamic: true
    sync: hold_last       # exact | nearest | hold_last

scalar:
  array: velocity         # auto -> 速度模长
  cmap: jet
  unit: m/s
  clim: { mode: percentile }  # percentile(默认, 全程1~99分位) | global | manual

camera:
  view: "+x"
  projection: parallel
  mode: fixed             # fixed | orbit | pan | dolly | follow | keyframes
  # preset: cinematic
  # keyframes: [ {progress: 0.0, position: [10,0,3]}, ... ]

output:
  dir: render
  name: animation
  mp4: true
  gif: true
  presentation: false     # true 时额外输出运镜版
```

## 运镜（camera animation）

| mode | 说明 | 关键参数 |
|------|------|----------|
| `fixed` | 固定视角（默认，科研定量） | `view` |
| `orbit` | 环绕模型 | `axis`, `angle_start/end` |
| `pan` | 焦点平移 | `start/end_focal_point` |
| `dolly` | 推近/拉远 | `start/end_scale`（parallel_scale 倍率） |
| `follow` | 跟随颗粒/质心 | `follow.type/offset` |
| `keyframes` | 关键帧插值（最灵活） | `keyframes[].progress` |

预设：`scientific`（固定 +x）、`turntable`（绕 z 360°）、`scientific_intro`（isometric 开场→切 +x）、`cinematic`（轻微 orbit）。

`interpolation`: `linear / smoothstep / smootherstep / catmull_rom`（默认 smoothstep）。默认 `lock_up_axis: z`（+z 始终朝上，运镜不翻滚），仅 `allow_roll: true` 才允许滚转。关键帧用 `progress: 0~1`，与 fps/stride 解耦。

`--presentation`（或 `output.presentation: true`）会在同一份数据上额外渲染一个运镜版本 `animation_presentation.mp4/.gif`。

## 无显示器 / headless

默认 `off_screen: true`。Linux 无显示器服务器若报错，可装：

```bash
conda install -c conda-forge vtk-osmesa    # 或 libgl / xvfb
```

缺 ffmpeg 时会明确报错并给出安装方法（不会静默失败）。

## 测试

```bash
python tool/pyvista_dem_render/tests/test_render.py
```

覆盖：默认视角方向（+z 上 / +y 右）、真实半径 1:2:4、MP4+GIF 输出、headless 运行。

## 文件结构

```text
tool/pyvista_dem_render/
├── render_dem.py      # CLI 入口（mode: color / vector / trails）
├── config.py          # 配置 dataclass + YAML
├── io.py              # 文件发现 / timestep / 字段识别 / inspect
├── camera.py          # 视角预设 + 运镜（三模式共用）
├── vector.py          # 速度矢量模式（glyph 箭头）
├── trails.py          # 颗粒轨迹模式（id 跨帧连接 pathlines）
├── renderer.py        # color 模式 actor 构建 + 帧循环
├── utils.py           # clim / ffmpeg 编码 / 日志
├── examples/render_config.yaml
└── tests/
```
