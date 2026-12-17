---
name: render-visrtx
description: Use when rendering DEM/DEMMS particle frames with NVIDIA VisRTX through the ANARI C API — native sphere geometry (no triangulation), OptiX path tracing with denoise, wall STL triangles, PNG stills, and renderer benchmarks against PyVista/gaussian splats. Trigger words: VisRTX, ANARI, OptiX, 光追渲染, 原生球体, 颗粒路径追踪, 渲染性能对比.
---

# render-visrtx

用 NVIDIA VisRTX（ANARI）渲染 DEM 颗粒帧：**VTK 只负责读文件，ANARI 负责场景描述，VisRTX/OptiX 负责 GPU 光追**。百万颗粒直接作为原生球体送到显卡，不生成任何球面三角形。

## 依赖

- **ParaView 6.2**（自带 `anari.dll` + `anari_library_visrtx.dll`，ANARI 0.15），无需安装 VisRTX SDK
- Python：`numpy`、`pyvista`（读 STL）、`Pillow`
- 工具路径：本 skill 的 `visrtx_dem_render/render_visrtx.py`

## 快速开始

```bash
# 单帧（默认 1920×1080、16 spp、OptiX 降噪、2× 超采样）
python <skill>/visrtx_dem_render/render_visrtx.py \
    --case <算例目录> --step 3240000 --out still.png

# 低分辨率预览
python .../render_visrtx.py --case <case> --step 3240000 --res 960 540 --samples 8 --ssaa 1

# 多帧基准（逐帧更新 position/radius + 重建 BVH + 渲染）
python .../render_visrtx.py --case <case> --step 3160000 --frames 5 --samples 8

# 相机取景
--view +z|-z|+x|-x|+y|-y      # +z = 从下往上看（左右镜像的俯视），与 PyVista 约定一致
--box xmin xmax ymin ymax zmin zmax   # 手动给取景范围
--parallel-scale 1.1          # 手动给正交视野半高
```

默认从 `output-gpu-serial/particle-*.vtk` 与 `wall-stl-*.stl` 读数据，按 `--step` 自动配对壁面。

## 关键参数

| 参数 | 默认 | 说明 |
|---|---|---|
| `--samples` | 16 | spp（含降噪时 8–16 足够） |
| `--ssaa` | 2 | 内部 N 倍分辨率渲染后降采样，边缘更干净 |
| `--renderer` | `quality` | `quality`/`interactive`/`fast` |
| `--tonemap` | `aces` | 色调映射，避免高光死白 |
| `--no-denoise` | off | 关闭 OptiX AI 降噪 |
| `--radius-scale` | 1.0 | 颗粒显示半径倍数（1.0 = 真实半径） |
| `--view` / `--box` | `+z` / 自动 | 相机 |
| `--paper-color` / `--stone-color` | 橙 / 深蓝 | 按 `type` 分色 |

## 必须知道的 9 个坑

1. **三角形索引参数名是 `primitive.index`**，不是 `index`。写错会得到撕裂、横穿场景的三角面片。
2. **球体几何不三角化**：`geometry "sphere"` + `vertex.position`(vec3) + `vertex.radius`(float) + `primitive.index`/`vertex.color` 可选。
3. **STL 零厚度壳要统一绕向**：DEMMS 壁面绕向不一致，按几何法向着色会出现整片黑面。渲染前按相机方向翻转（法向朝外时交换顶点顺序），并开 `cullTriangleBackfaces`。
4. **`denoise` 才是画质关键**：只调 spp 不解决问题。`quality` 渲染器支持 `denoise`、`tonemap`、`cullTriangleBackfaces`、`pixelSamples`、`maxRayDepth`。
5. **光源用 `irradiance`（vec3），不是 `intensity`**；`angularDiameter = 0` 得到硬阴影、低噪声。方向光三个参数：`direction` / `color` / `irradiance`。
6. **`channel.color` 用 `ANARI_DATA_TYPE` 传值**；`anariMapFrame` 是 6 参数（`&w, &h, &type`），不是 3 参数。
7. **ANARI 枚举值不是 1/2/3**：`ARRAY1D=504`、`GEOMETRY=509`、`SURFACE=515`、`FLOAT32_VEC3=1070`、`UFIXED8_RGBA_SRGB=2003`（详见 README）。
8. **正交相机**：`camera "orthographic"` + `height = 2 × parallel_scale` + `aspect`。
9. **每帧只更新数组**：`vertex.position` / `vertex.radius` 重新 set + commit 即可，world/camera/material 不重建。


## 速度矢量 / 流线

VisRTX 不负责生成矢量或流线，只渲染已有几何。生成由脚本完成：

```
static-flow.vtk (649,926 单元)
   ↓ 分层抽样 2000 个点
   ↓ 每点 = 箭杆 cylinder + 箭头 cone（长度 0.005|v|）
   ↓ jet 色阶分 20 箱（每箱一种材质色）
VisRTX 渲染
```

```bash
python .../render_visrtx.py --case <case> --flow static-flow.vtk \
    --arrows 2000 --arrow-factor 0.005 --arrow-radius 0.05 --arrow-opacity 0.5 \
    --res 1920 1080 --samples 16 --out arrows.png
```

| 参数 | 默认 | 说明 |
|---|---|---|
| `--flow` | 关 | 流场 VTK（POLYDATA + VECTORS gas_velocity） |
| `--arrows` | 2000 | 抽样箭头数（百万级颗粒务必抽样） |
| `--arrow-factor` | 0.005 | 箭头长度 = factor × \|v\| |
| `--arrow-radius` | 0.045 | 箭杆半径 / 箭头长度 |
| `--arrow-opacity` | 0.5 | 箭头透明度（`alphaMode=blend`） |
| `--arrow-bins` | 20 | jet 分箱数（VisRTX matte 不吃逐原语颜色） |
| `--arrow-clim` | 自动 | 色标范围（默认 0–99.5 分位） |

渲染后自动在右侧叠加 colorbar（标题 `Gas speed |v| (m/s)`）。

> **色带必须与 `figure-cej` / `render-pyvista` 同一套**：默认 ParaView
> **Rainbow Uniform**（Blue to Red），需要深端点时用 **Jet**，不用 turbo/viridis。
> 脚本里若仍写着 `jet`，改为锚点一致的彩虹；出图后用
> `figure-cej/scripts/compare_colormap.py --preset rainbow_uniform` 核对取色。
> 同一报告里 PyVista 图与 VisRTX 图并排时，两条 colorbar 必须完全相同。
箭头用 `physicallyBased` + `emissive` 材质，避免被遮挡阴影染黑；壁面/颗粒仍用 `matte`。

流线（streamline）同理：积分流场得到 polyline 顶点后，可用 ANARI `curve`（逐顶点半径 = 3D tube）渲染。

10. **逐原语颜色不生效**：VisRTX 的 `matte` 忽略 `vertex.color` / `primitive.color`。
    需要按色阶分箱（每箱一个材质），或改用 `physicallyBased` + `emissive`（自发光，不受光照影响）。

## 性能（RTX 4090 D，1.17 M 颗粒，1920×1080）

| | PyVista | VisRTX |
|---|---|---|
| 更新 + 渲染 | 0.20 s | **0.054 s**（8 spp + denoise + 2×SSAA） |
| 几何量 | 1.17 M splat | 1.17 M 原生球体，0 三角形 |

瓶颈通常在 **legacy ASCII VTK 解析**（~1.35 s/帧），不是渲染器。换二进制 VTP 或缓存成 npy 收益最大。

## 排错

| 现象 | 原因 |
|---|---|
| 全黑 / 只有轮廓 | 光源 `intensity`（应 `irradiance`）；或法向朝外 |
| 三角面撕裂 | 参数写成 `index`（应 `primitive.index`） |
| 壁面黑斑、噪点 | 没开 `denoise` / `cullTriangleBackfaces`；绕向未统一 |
| 图像发灰发暗 | 没设 `tonemap`；或灯太少（建议 3 盏：主 + 两侧补） |
| `Failed initializing VisRTX MDL support.` | 无害警告（本机未装 MDL SDK），忽略 |

## 文件

- `visrtx_dem_render/render_visrtx.py` — 渲染器 + 基准
- `visrtx_dem_render/README.md` — ANARI 调用细节、枚举表、性能复现
- `visrtx_dem_render/paraview/render_visrtx_pv.py` — **ParaView 5.13 + 内置 VisRTX**（pvpython）
  批量出图：粒子 Glyph 球 + 壁面 STL + 白底透明 + 自适应平行投影构图
- `visrtx_dem_render/paraview/compose_visrtx.py` — VisRTX 透明底 PNG 合成 白底 + matplotlib 色标
- `viewer/make_viewer_data.py` — 末帧 VTK → 交互查看器数据（base64 浮点数组 + STL 字节）
- `viewer/make_viewer.py` — 数据 → **单文件 three.js `InstancedMesh` 交互查看器**（全量颗粒 + 真实半径）

## 两条路线（按环境选）

| 路线 | 何时用 | 入口 |
|---|---|---|
| **ANARI C API 直调 VisRTX** | 有 `anari_library_visrtx` / 需要百万颗粒原生球、自己控相机 | `visrtx_dem_render/render_visrtx.py` |
| **ParaView 5.13 内置 VisRTX** | 只有官方 ParaView 包、要批量出如图/壁面混合/带色标 | `visrtx_dem_render/paraview/render_visrtx_pv.py` |

**本机（无 ANARI 时的实测路线）**：

- ParaView 官方 MPI 包里自带 `libVisRTX.so.0.1.6` + `liboptix.so.6`，**不用装 SDK**；
- 启动 pvpython 会打印 `VisRTX 0.1.6, using devices: 0: Tesla V100-...` 即认可用；
- **必须 `DISPLAY=:2`（Xvfb 2560×1440）**：否则 `bad X server connection`，且截图被真实 X 屏
  限制在 1024×699。`sudo apt install xvfb` 后 `Xvfb :2 -screen 0 2560x1440x24 -nolisten tcp &`；
- **相机要设两次**：`Render(view)` 会把 `CameraParallelScale` 按包围盒重置（实测 0.17 → 0.543）。
  顺序：设光追质量 → Render → 再设相机/scale → Render；
- 平行投影取景按**合并包围盒（粒子 + 壁面 STL）**的 8 角点投到相机 right/up，
  `scale = max(half_h, half_w/aspect) / 0.88`；
- 画质：`Denoise=1`（关键）+ `SamplesPerPixel` 32–64 + `UseAmbientOcclusion=1`；
- 壁面：`STLReader` + `Show`，`Opacity=0.22`、`DiffuseColor=[0.62,0.65,0.70]`；
- 色标：**不要用 VTK scalar bar**（5.13 属性名全变，`Width/Position2` 直接抛异常），
  改透明底出图 + matplotlib 烘焙，见 `demms-report/references/render-pitfalls.md`。

### 交互式末帧查看器（three.js）

参考 DEMMS 控制台（`http://172.16.1.174:8095/`）：**`InstancedMesh` + `SphereGeometry`**，
全量颗粒、每颗粒真实半径、`setColorAt` 按速度 turbo 着色（不要合并成 GLB 抽稀）。
数据用紧凑 `Float32Array` base64 内嵌，10000 颗 ≈ 4 MB；>12 万颗退化成 `THREE.Points`。
壁面 STL 以 base64 内嵌，手写 binary/ASCII STL 解析（classic build 无 `STLLoader`）；
`OrbitControls` 环绕/缩放/平移，白底 + `HemisphereLight` + 两盏方向光。
详见 `references/paraview-and-viewer.md`。

## 数学公式（强制）

本节是 `math-typesetting` 的落地摘要；完整细则见同目录
`references/math-typesetting.md`（本 skill 自带的只读副本，勿手改）。

- 公式一律用目标格式的**原生对象**：DOCX/PPTX → OMML；MD → `$...$`；HTML → KaTeX/MathJax。禁止截图、禁止文本框拼上下标。
- 变量斜体、向量/张量粗斜体；常数 e/i/π、微分算子、函数名、描述性下标、单位一律正体。
- 数值与单位之间留空格：`25 m/s`、`100 Pa`。
- 交付前必须打开文件确认渲染：无乱码、无缺字、上下标正确、不溢出、无未渲染的 LaTeX 残留。
