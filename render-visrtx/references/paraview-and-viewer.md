# ParaView + VisRTX 渲染与交互查看器（本项目实测）

> 本文件是 `render-visrtx` 在 **ParaView 桌面版（Linux 服务器）** 场景下的补充做法：
> 与 `visrtx_dem_render/`（ANARI C API 直调 VisRTX）互补。
> 适用：没有 VisRTX SDK、只想用 ParaView 自带光追后端批量出静图/动画帧，并把末帧做成可拖动网页。

## 1. 环境：ParaView 5.13 自带 VisRTX，不用装 SDK

官方包 `ParaView-5.13.2-MPI-Linux-Python3.10-x86_64.tar.gz`（约 657 MB）里：

```
lib/libVisRTX.so.0.1.6     ← VisRTX 光追后端
lib/liboptix.so.6.0.0      ← OptiX
lib/libembree3.so.3.13.1
```

下载慢时用 `aria2c -x16 -s16`（单连接 ~20 KB/s，多连接 30 MB/s）。解包后：

```bash
/opt/paraview/bin/pvpython --version   # paraview version 5.13.2
```

确认后端的三种输出（出现在 pvpython 启动日志里）：

```
VisRTX 0.1.6, using devices:
 0: Tesla V100-PCIE-32GB (Total: 34.1 GB, Available: 33.7 GB)
```

## 2. 渲染脚本要点（`render_visrtx.py`）

管道：

```
LegacyVTKReader(particle-*.vtk)
  → Calculator: ResultArrayName='speed', Function='mag(velocity)', AttributeType='Point Data'
  → Glyph(Sphere, ScaleArray=['POINTS','radius'], ScaleMode='All Points')
```

STL 壁面：`STLReader(FileNames=[*.stl])` + `Show(...)`，`Representation='Surface'`，
`Opacity=0.22`，`DiffuseColor=[0.62,0.65,0.70]`，`Ambient=0.25`。

### 2.1 必须注意的 ParaView 属性名（5.13 实测）

| 目的 | 属性 | 备注 |
|---|---|---|
| 开启光追 | `view.EnableRayTracing = 1` | 必须先设它，再设 `BackEnd` |
| 后端 | `view.BackEnd = 'VisRTX'` | 默认 `'OSPRay raycaster'` |
| 采样 | `view.SamplesPerPixel = 64` | 8–16 + 降噪就够；32–64 更干净的静图 |
| 降噪 | `view.Denoise = 1` | **画质关键**，比加 spp 更有效 |
| 阴影 | `view.Shadows = 1` | |
| 环境光遮蔽 | `view.UseAmbientOcclusion = 1` + `AmbientSamples = 32` | |
| 灯 | `view.LightScale = 1.1` | |
| 背景 | `view.Background = [1,1,1]`、`Background2 = [1,1,1]` | 白底；标题栏透明用 `SaveScreenshot(..., TransparentBackground=1)` |
| 画幅 | `view.ViewSize = [W,H]` | **只写 ViewSize 不够** |
| 截图尺寸 | `SaveScreenshot(png, view, ImageResolution=[W,H])` | 见 2.2 的 X 屏幕限制 |

不存在的属性：`UseSoftwareRendering`、`TransparentBackground`（它是 `SaveScreenshot` 的参数，不是 view 的）、
`MaximumNumberOfSamples`。scalar bar 的 `bar.Width` / `bar.Position2` 在 5.13 也报
`NotSupportedException`（用 `ScalarBarLength`/`ScalarBarThickness`/`Position`）——**干脆不用 VTK 的
scalar bar**，渲染后 matplotlib 烘焙（见 `demms-report/references/render-pitfalls.md`）。

### 2.2 截图尺寸被 X 屏幕卡住 → 起 Xvfb

在 Ubuntu 桌面上，`SaveScreenshot(..., ImageResolution=[1600,900])` 实际只出 **1024×699**，
因为截图被真实 X 屏幕（1024×768）限制。解决：

```bash
sudo apt-get install -y xvfb
nohup Xvfb :2 -screen 0 2560x1440x24 -nolisten tcp > /tmp/xvfb2.log 2>&1 &
DISPLAY=:2 /opt/paraview/bin/pvpython render_visrtx.py ...
```

`DISPLAY=:2` 后 1600×900 截图正常。

### 2.3 相机：Render 会重置 CameraParallelScale，必须设两次

**实测**：设完 `view.CameraParallelScale = 0.17` 后调 `Render(view)`，
回读 `CameraParallelScale` 变成 `0.543`（ParaView 按包围盒自动 fit）。
所以：

```
先设光追/质量  →  Render(view)  →  再设相机 + CameraParallelScale  →  再 Render(view)
```

平行投影取景公式（合并包围盒 = 粒子 + STL，避免壁面比颗粒大时画面偏小）：

```python
half_w, half_h = project_extent(merged_bounds, vdir, up)   # 8 角点投到 right/up
scale = max(half_h, half_w / aspect) / fill     # fill ≈ 0.88
view.CameraParallelProjection = 1
view.CameraParallelScale = scale                # 之后再 Render 一次
```

倾斜视角（如 05 的 +12°）：`vdir` 绕 `up` 轴转 `tilt` 角后再投影，公式同上。

### 2.4 白底 + 色标

VisRTX 直出透明底（`TransparentBackground=1`），外层用 PIL 合成白底，
再拼 matplotlib 生成的竖直色标（`compose_visrtx.py`）：

```
pvd -> RGBA -> alpha_composite(白底) -> 拼右侧色标条 -> final.png
```

同一帧的 `clim` 存进同名 `.json`（`{'clim':[0,vmax], 'axis','up','tilt','bounds'}`），供合成与网页复用。

## 3. 交互式末帧查看器（three.js + InstancedMesh）

参考 DEMMS 控制台（`http://172.16.1.174:8095/`）的做法：**不要把 GLB 合并几何抽样**，
用 **InstancedMesh + SphereGeometry**，全量颗粒、每颗粒真实半径：

```js
const geo = new THREE.SphereGeometry(1, n <= 30000 ? 10 : 6, n <= 30000 ? 8 : 4);
const mesh = new THREE.InstancedMesh(geo, mat, n);
const M = new THREE.Matrix4(), q = new THREE.Quaternion();
const p = new THREE.Vector3(), s = new THREE.Vector3(), c = new THREE.Color();
for (let i = 0; i < n; i++) {
  const r = radius[i];                    // 真实半径（米）
  p.set(pos[3*i], pos[3*i+1], pos[3*i+2]);
  s.set(r, r, r);
  M.compose(p, q, s);  mesh.setMatrixAt(i, M);
  c.setRGB(...turbo((speed[i] - s0) / (s1 - s0)));
  mesh.setColorAt(i, c);                  // 每实例颜色
}
mesh.instanceMatrix.needsUpdate = true;
mesh.instanceColor.needsUpdate = true;
```

- 颗粒数据用**紧凑数组 + base64** 内嵌（pos/rad/speed 各 `Float32Array`），比 GLB 小得多，
  10000 颗 ≈ 4 MB JSON -> 4.9 MB 单文件 HTML；
- >12 万颗时退化成 `THREE.Points`（`PointsMaterial{size, vertexColors, sizeAttenuation}`）；
- 壁面 STL：读原始字节（base64），手写 binary/ASCII STL 解析（`THREE.STLLoader` 在 classic build 里没有）；
  `MeshStandardMaterial{ transparent:true, opacity:0.16, side:DoubleSide, depthWrite:false }`；
- 相机：`PerspectiveCamera(38°, aspect, maxDim/1000, maxDim*50)`，`OrbitControls`：
  `enableDamping=true, dampingFactor=0.08, autoRotate`，`minDistance=maxDim*0.05`；
- 光照：`HemisphereLight` + 两盏 `DirectionalLight`（主 + 补），白底 `scene.background = 0xf5f4f0`；
- 图例：HTML 画 turbo 色带 + 刻度（不要 canvas）；
- 交互开关：壁面/颗粒显隐、自动旋转、重置视角；`renderer.setPixelRatio(min(devicePixelRatio,2))`。

**文件**（本仓库对应 skill 的 scripts 可复用）：

- `visrtx_dem_render/paraview/render_visrtx_pv.py` — pvpython 脚本（壁面 + 白底 + 自适应构图）
- `visrtx_dem_render/paraview/compose_visrtx.py` — 透明底 -> 白底 + 色标
- `viewer/make_viewer_data.py` — VTK -> viewer JSON（base64 数组 + STL）
- `viewer/make_viewer.py` — 数据 JSON -> 单文件 three.js InstancedMesh HTML

## 4. 排错

| 现象 | 原因 / 解决 |
|---|---|
| `bad X server connection. DISPLAY=` | 用 `DISPLAY=:2`（Xvfb）跑 pvpython |
| 截图只有 1024×699 | X 屏幕太小；用 2560×1440 的 Xvfb |
| 画面过小/偏 | `Render` 重置了 CameraParallelScale；**设两次相机**（见 2.3） |
| 噪点多 | `Denoise=1` 要开；`SamplesPerPixel` 32–64；`UseAmbientOcclusion=1` |
| 壁面看不见 | STL 路径基于 run 目录上一级；`Opacity` 0.22；白底要 `TransparentBackground=1` 再合成 |
| 色标挤成一行 | 不用 VTK scalar bar，改 matplotlib 烘焙（见 `demms-report/references/render-pitfalls.md`） |
| 交互页里颗粒太小/太大 | 相机 distance 用 `maxDim` 自适应；`controls.minDistance = maxDim*0.05` |
