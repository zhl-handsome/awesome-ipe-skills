---
name: render-pyvista
description: Use when the user wants to render DEM/DEMMS discrete-element simulation results (particle VTK/VTP/VTU/PVTU frames plus wall STL) into scientific MP4/GIF animations with PyVista, or asks to visualize, animate, or post-process DEM particle data (velocity, radius, force, wear fields) into presentation-ready videos with a fixed quantitative camera or camera animation, including velocity-vector (glyph) plots or particle trajectory (pathline) plots.
---

# render-pyvista

把 DEM / DEMMS 结果渲染成科研级 MP4 + GIF 动画。**工具内置于本技能目录**：`pyvista_dem_render/`（相对本 `SKILL.md` 所在目录；Linux/macOS 如 `~/.claude/skills/render-pyvista/pyvista_dem_render/`，Windows 如 `%USERPROFILE%\.claude\skills\render-pyvista\pyvista_dem_render\`）。

> 若当前项目 `tool/` 下已有本工具（如 02-DEMMS-SAG-Mill），**优先用项目内副本**——技能内副本是分发快照，避免两份漂移。

## 默认渲染约定（用户不指定任何参数时）

- **视角** `+x`：相机在 +x 看向 -x，`+z` 屏幕向上、`+y` 屏幕向右、`+x` 朝屏幕外。
- **投影**：`parallel`（尺寸稳定，无透视变化）。
- **颗粒**：真实 `radius` 渲染，`gaussian` 模式（`vtkPointGaussianMapper`，直径 = `2×radius×radius_scale`）。
- **着色**：速度模长 `|velocity|`，`cmap=jet`，clim 取全程 1~99 分位（单一固定值，极端飞溅颗粒不压扁色带）；colorbar 竖直放在右下角。
- **壁面**：浅灰 `#c8cdd2`，`opacity 0.5`，无光照（`lighting=False`）。
- **分辨率** 1920×1080；**MP4** 30 fps；**GIF** 15 fps。
- **GIF 封面**：首帧固定复制动画**末帧**（插入 PPT / 静态预览时显示最终状态；播放时从末帧起再循环）。

## 工作流程

1. 确认结果目录，用 glob 或 `inspect` 找出 particle 文件（`.vtk/.vtp/.vtu/.pvtu/.pvtp`）与 wall 文件（`.stl/.vtk/...`）。

   ```bash
   # SKILL_DIR = 本 SKILL.md 所在目录（Claude: ~/.claude/skills/render-pyvista；Codex: ~/.codex/skills/render-pyvista）
   SKILL_DIR=~/.claude/skills/render-pyvista
   TOOL="$SKILL_DIR/pyvista_dem_render/render_dem.py"
   python "$TOOL" inspect <任一 particle 文件>
   ```

2. 检查 `inspect` 输出的 point arrays，判断 **radius 数组**（`radius/diameter/particle_radius`…）和 **velocity 数组**（`velocity/vel/U` 或 `vx/vy/vz`）。diameter 会自动 `/2`。找不到 radius 时**不要静默用任意尺寸**——要么 `--radius-array xxx`，要么 `--constant-radius R`，要么先问用户。
3. 把识别结果报告给用户（文件数、frame 数、radius 数组、velocity 数组、默认标量、clim）。
4. 生成 `render_config.yaml`（可参考技能内 `pyvista_dem_render/examples/render_config.yaml`）。
5. 运行渲染：

   ```bash
   python "$TOOL" --particles "结果目录/particle-*.vtk" --walls "结果目录/wall-*.stl" --output render
   ```

   或 `--config render_config.yaml`。
6. 报告输出路径（`render/animation.mp4`、`render/animation.gif`、`render/render_log.txt`）。
7. 只有识别有歧义（多个候选数组、无法判断 timestep、无法判断 radius）时才停下来问用户。

## 两种扩展模式（`--mode`）

同一套相机 / 壁面 / clim / 输出配置，只换画法：

```bash
# 速度矢量图：每颗粒一个箭头，方向=velocity，长度∝|v|，颜色=|v|
python "$TOOL" --config render_config.yaml --mode vector
#   调箭头长度: --factor 0.075（= |v|*factor 世界坐标）

# 颗粒轨迹图：同一颗粒靠 id 数组跨帧连接（方法源自知识库 paraview-particle-pathlines）
python "$TOOL" --config render_config.yaml --mode trails
#   调轨迹密度/窗口: --every 5 --static-every 10 --window 30
```

- vector 输出 `animation_vector.mp4/.gif` + 首中末三张静帧；trails 输出 `animation_trails.mp4/.gif` + `animation_trails_static.png`（全时段总览）。命名前缀取 `output.name`。
- trails 需要 `id` 数组（候选 `id/particle_id/p_id/pid`），缺失会明确报错。
- 两个模式的相机与 color 模式**同一代码路径**（`CameraPlan` + 全程粒子全局 bounds + 平行投影），同 case 三个动画视角严格一致。
- 轨迹断点（某帧缺该 id）前向填充，不画横穿计算域的假线；轨迹线沿程按 |v| 着色。

## 常用变体

```bash
# 换视角 / 着色 / 范围
--view +z   --scalar force   --cmap turbo   --clim 0 5

# 运镜（演示版）
--presentation                     # 额外输出 animation_presentation.mp4/.gif（cinematic 环绕）
--preset turntable                 # 绕 z 360°
--preset scientific_intro          # isometric 开场 -> 切回 +x 标准视角
--camera-mode orbit --axis z       # 或 pan / dolly / follow / keyframes

# 只看局部 / 抽样 / 时间标注
--start 0 --end 20 --stride 2 --resolution 1280 720
```

运镜预设与模式（`fixed/orbit/pan/dolly/follow/keyframes`，插值 `smoothstep/smootherstep/catmull_rom`，默认锁定 +z 朝上）详见技能内 `pyvista_dem_render/README.md` 和 `examples/render_config.yaml`。

## 注意

- timestep 从文件名最后一组数字提取（`particle_000100.vtk` → 100），数值排序；识别不了时用 `--config` 里 `particles.timestep_regex` 指定。
- 默认 `off_screen`，headless 环境缺渲染后端或 ffmpeg 时按 `README.md` 的提示安装，不要静默失败。
- 每次渲染自动写 `render_config_used.yaml` + `render_log.txt`，保证可复现。
- 依赖：`pyvista>=0.44, vtk>=9.2, numpy, PyYAML` + PATH 里的 ffmpeg（`pyvista_dem_render/requirements.txt`）。
- 冒烟测试：`python pyvista_dem_render/tests/test_render.py`（5 项：相机约定 / 半径 1:2:4 / 逐帧颜色 / 端到端 / vector+trails）。

## 数学公式（强制）

本节是 `math-typesetting` 的落地摘要；完整细则见同目录
`references/math-typesetting.md`（本 skill 自带的只读副本，勿手改）。

- 公式一律用目标格式的**原生对象**：DOCX/PPTX → OMML；MD → `$...$`；HTML → KaTeX/MathJax。禁止截图、禁止文本框拼上下标。
- 变量斜体、向量/张量粗斜体；常数 e/i/π、微分算子、函数名、描述性下标、单位一律正体。
- 数值与单位之间留空格：`25 m/s`、`100 Pa`。
- 交付前必须打开文件确认渲染：无乱码、无缺字、上下标正确、不溢出、无未渲染的 LaTeX 残留。

## 后处理工程约束

借自 `SciMate-AI/HPC-Skills` 的 `hpc-paraview`（只读参考，未安装）：

- **先确认数据集类型再选 reader**，不要凭扩展名猜语义。
- **同一脚本里不要混用 `pvbatch` 与远程 `Connect()`**。
- **状态文件（`.pvsm`）不存绝对路径**，除非明确就是要绑定本机路径。
- **不要在集群登录节点跑重渲染/批量抽帧**，走批处理队列。
- 交付时写清执行路径：GUI / `pvpython` / `pvbatch` / `pvserver`，并附可复现脚本。

### 什么时候切到 pvpython / pvbatch

PyVista 是默认路径；遇到下列情况改用 ParaView 的 Python 接口（同一套 `.py` 脚本，换解释器执行）：

| 情形 | 选择 | 原因 |
|---|---|---|
| 百万颗粒、几十个时间步批量出图 | `pvbatch` | 无 GUI、可在队列里跑、内存与并行控制更好 |
| 复杂过滤器链（切片→等值面→流线→体渲染） | `pvbatch` | 原生管线不用在 PyVista 里重搭 |
| 需要和同事共享一套 ParaView 状态 | `.pvsm` + 脚本 | 但要遵循"状态文件不存绝对路径" |
| 交互调相机/配色，调好后固化 | `pvpython` → 固化成 `pvbatch` | 先交互试，再批处理 |
| 集群上跑 | `pvbatch` + 调度脚本 | **不要在登录节点跑重渲染** |

脚本骨架（两条硬约束：不与远程 `Connect()` 混用；路径用相对或变量注入）：

```python
from paraview.simple import *

case = os.environ["DEMMS_CASE"]           # 由外部注入，不写死绝对路径
reader = OpenDataFile(os.path.join(case, "run", "particle-*.vtp"))
reader.UpdatePipeline()

view = GetActiveViewOrCreate("RenderView")
Show(reader)
ColorBy(GetActiveSource(), ("POINTS", "velocity"))
view.ViewSize = [1920, 1080]

SaveScreenshot(os.path.join(case, "fig", "frame_%04d.png" % step),
               view, ImageResolution=[1920, 1080])
```

### ParaView + VisRTX 实测要点（本机 V100 / Ubuntu 24）

- **ParaView 官方包里自带 VisRTX**（`lib/libVisRTX.so.0.1.6` + OptiX），不用另装 SDK；
  pvpython 启动打印 `VisRTX 0.1.6, using devices: 0: Tesla V100-...` 即可用。
- **无头要跑 `DISPLAY=:2`（Xvfb 2560×1440）**：否则报 `bad X server connection`，
  且截图被真实 X 屏（1024×768）卡成 1024×699。
- **`CameraParallelScale` 会被 `Render` 重置**（实测 0.17 → 0.543）；设完相机后要再 `Render` 一次才生效。
- 平行投影取景按**合并包围盒（粒子 + 壁面 STL）**的 8 个角点投到相机 right/up 方向，
  `scale = max(half_h, half_w/aspect)`；不要用渲染后像素占比反推（会被壁面/颗粒混合误导）。
- 画质：`EnableRayTracing=1` + `BackEnd='VisRTX'` + `Denoise=1` + `SamplesPerPixel` 32–64
  + `UseAmbientOcclusion=1`；低噪点靠降噪，不是只加 spp。
- 壁面 STL：`STLReader` + `Show(..., Opacity=0.22)`；白色背景用
  `SaveScreenshot(..., TransparentBackground=1)` 出透明底，再 PIL 合成白底。
- 色标：VTK scalar bar 在 5.13 属性名变化大（`Width`/`Position2` 抛异常），**渲染后 matplotlib 烘焙**。
- 交互式末帧：three.js **`InstancedMesh` + `SphereGeometry`**（全量颗粒 + 真实半径 + `setColorAt`），
  数据用 Float32Array base64，不要合并 GLB 抽稀。

可复用脚本见 `render-visrtx` 技能：`visrtx_dem_render/paraview/render_visrtx_pv.py`、
`compose_visrtx.py`，以及 `viewer/make_viewer*.py`。

## 标量着色：固定彩虹色带

标量场（速度、温度、受力、磨损）的色带与 `figure-cej` **同一套规则**：
默认 **ParaView Rainbow Uniform（Blue to Red）**，需要深蓝/深红端点时用 **Jet**，
不用 turbo / viridis——理由是同报告里要和 ParaView 截图对得上。

```python
import pyvista as pv
from matplotlib.colors import LinearSegmentedColormap

# ParaView "Rainbow Uniform" / "Blue to Red Rainbow"
PV_RAINBOW = LinearSegmentedColormap.from_list("pv_rainbow", [
    (0.00, "#0000FF"), (0.25, "#00FFFF"), (0.50, "#00FF00"),
    (0.75, "#FFFF00"), (1.00, "#FF0000")], N=256)

pl.add_mesh(mesh, scalars="velocity", cmap=PV_RAINBOW,
            clim=(V_MIN, V_MAX), n_colors=11,          # 11 级离散，减少伪条带
            scalar_bar_args={"title": "Velocity (m/s)",
                             "n_labels": 5, "vertical": True})
```

等价写法（走 VTK 原生预设，与 ParaView 逐位一致）：

```python
lut = pv.LookupTable()
lut.SetNumberOfTableValues(11)
lut.SetRange(V_MIN, V_MAX)
import vtk
vtk.vtkColorTransferFunction().ApplyPreset("Rainbow Uniform")  # 或 "Jet"
```

### 三条硬要求

1. **`clim` 全帧固定**：动画里每帧自动重标定会让颜色闪烁、跨帧不可比。
   先统计所有时间步的 `min/max`，再定死 `clim=(vmin, vmax)`；跨算例对比时用同一个范围。
2. **scalar bar 必须有标题与单位**，`n_labels` 取 4–6；否则彩虹色带没有数量线索。
3. **至少 11 级离散或叠加等值线**：连续过渡在 rainbow 上会出现"假条带"，看着像物理分层。

### 与 ParaView 对齐的校验

导出 PNG 后裁出 colorbar 条带，跑一次取色比对（脚本在 `figure-cej` 里）：

```bash
python C:/Users/zhl/.codex/skills/figure-cej/scripts/compare_colormap.py \
       my_cbar.png --preset rainbow_uniform
```

偏差 > ±5/255 通常是 `clim` 范围不一致、用了对数标定、或中途换了色带。

## 无显示器环境（Linux 服务器 / SSH）

PyVista 默认需要 OpenGL 上下文。集群或纯 SSH 下二选一：

```python
import pyvista as pv
pv.start_xvfb()          # 需要系统装 xvfb
```

或外层包一层 `xvfb-run -a python render_dem.py ...`。
若 VTK 是 EGL/OSMesa 构建，则无需 xvfb，直接离屏。
