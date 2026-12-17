# VTK / PyVista 出图的三个硬坑（色标、相机、坐标轴）

> 适用：用 PyVista/VTK 在服务器上做 DEMMS 颗粒云离屏渲染（EGL 或 X）。
> 结论先行：**色标不要在 VTK 里画，渲染后烘焙；相机用平行投影并渲染后设 `parallel_scale`；
> 倾斜视角的包围盒要按相机基向量投影，不能按世界轴算。**

## 1. 色标（colorbar）：VTK 的 scalar bar 会糊成一行

### 现象

`plotter.add_scalar_bar(..., position_x=0.885, width=0.06, height=0.42)` 在 1800×1000 画布上：

- 刻度文字挤成 `0.000.480.971.461.94` 一行，互相重叠；
- 色标压在颗粒上，与左下角 XYZ 坐标轴打架；
- 换 n_labels / fmt 都不解决——不是参数问题，是**可用宽度只有视口 6%**，VTK 排不下竖向刻度标签。

### 做法：渲染时不留色标，渲染后用 matplotlib 烘焙

```python
import io
import numpy as np
from PIL import Image
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import cm, colors

CMAP = 'turbo'
_BAR_CACHE = {}

def make_bar(clim, height_px):
    """竖直色标条，按 (clim, 高度) 缓存，避免逐帧重画。"""
    key = (round(clim[0], 6), round(clim[1], 6), int(height_px))
    if key in _BAR_CACHE:
        return _BAR_CACHE[key]
    fig = plt.figure(figsize=(1.55, height_px / 100.0), dpi=100)
    ax = fig.add_axes([0.10, 0.04, 0.26, 0.92])
    cb = fig.colorbar(cm.ScalarMappable(norm=colors.Normalize(*clim), cmap=CMAP),
                      cax=ax, orientation='vertical')
    cb.set_label('|v| (m/s)', fontsize=13, labelpad=6)
    cb.ax.tick_params(labelsize=11, length=3)
    buf = io.BytesIO()                       # 不要落盘！
    fig.savefig(buf, format='png', dpi=100, facecolor='white')
    plt.close(fig)
    buf.seek(0)
    bar = Image.open(buf).convert('RGB')
    bar.load()
    _BAR_CACHE[key] = bar
    return bar

def compose_colorbar(src, dst, clim):
    im = Image.open(src).convert('RGB')
    bar = make_bar(clim, im.height)
    canvas = Image.new('RGB', (im.width + bar.width, im.height), 'white')
    canvas.paste(im, (0, 0))
    canvas.paste(bar, (im.width, 0))
    canvas.save(dst)
```

要点：

1. **色标放在画布外延**（右侧加宽 `bar.width`），不和三维内容抢空间；
2. **数据范围固定**（`clim` 由末帧 p99.5 或全场最大值定），逐帧同一色标，动画可比；
3. **缓存在 `_BAR_CACHE`**，21 帧动画只画一次色标；
4. **用 `BytesIO`，不要写 `/tmp/_cbar.png`**——多进程并行渲染（8 个算例同时跑）会争同一临时文件，
   报 `FileNotFoundError: '/tmp/_cbar_xxx.png'`。这是实测踩到的。

## 2. 相机：自动拟合不可靠，用平行投影 + 渲染后赋 `parallel_scale`

### 现象

- `reset_camera()` 按**外接球**拟合，细长几何（1 m 筒、1.22 m 柱）留一大片白；
- `camera.parallel_scale = x` 在首次渲染前赋值会被窗口初始化覆盖；
- 透视相机沿长轴看（筒/柱轴），近处颗粒被放大成"糊墙"，看不出截面。

### 做法

```python
pl.camera_position = [(center + view_dir * dist).tolist(), center.tolist(), up_vec.tolist()]
pl.camera.up = up_vec.tolist()
pl.camera.focal_point = center.tolist()
pl.enable_parallel_projection()
pl.render()                                  # 先让窗口建立
desired = max(proj_h / 2.0, proj_w / (2.0 * aspect)) * 1.10
pl.camera.parallel_scale = desired            # 渲染后赋值：实测占用约 93%，一次到位
pl.render()
pl.screenshot(out)
```

- `dist` 取 `3 × max(ext)`，平行投影下距离不影响大小；
- `aspect = 画布宽/高`，**画布宽高比要按投影后的几何比例设定**（见下条），否则必有留白；
- 轴向（沿筒/柱轴）看时优先平行投影，避免近大远小。

## 3. 视角：先定"沿哪根轴看"，再按相机基向量算投影尺寸

### 选择规则（DEMMS 算例通用）

1. 视线 = 包围盒**最短轴**（最长边横跨画面）；
2. 若最短轴恰好是**重力轴**，退到次短轴（避免俯视把床层压扁）；
3. 画面上方向 = 重力轴（视线不是重力轴时），否则取剩余最长轴；
4. 允许逐算例覆盖：斜 45°、轴向切片等。

### 倾斜后必须重算投影包围盒

按世界轴直接取 `ext[宽轴]`、`ext[高轴]` 算尺寸，在 45° 斜视下会**偏小约 3 倍**，结果画面被裁掉或过近。
正确做法是把包围盒 8 个角点投到相机基向量：

```python
vdir = 视线单位向量（已按 azimuth / elevation 旋转）
right = normalize(cross(vdir, up))
up_p  = cross(right, vdir)
rel   = corners - center                       # 8 个角点
proj_w = float(np.abs(rel @ right).max() * 2)
proj_h = float(np.abs(rel @ up_p ).max() * 2)
```

倾斜角的优先级：**命令行显式给的值 > 算例默认 > 8°**。别让算例默认覆盖 CLI（否则 `--tilt 0` 不生效，
"纯轴向"变体实际被斜 45° 渲染）。

### 看内部结构：轴向切片

沿筒轴看整根 1 m 筒时，颗粒会叠成一片。加**薄层切片**（保留 `|y - y_c| <= w/2`）能看清挡板提升-抛落截面；
切片厚度给到粒径的 20–40 倍（如 r=5 mm、厚 160 mm）。切片属于**展示手段，不是数据**，
图注必须写明"轴向切片 ±80 mm、显示颗粒数 N"，并在旁边保留完整视角的对照图。

## 4. 坐标轴三视图：`label_size` 要传二元组

pyvista 0.49 上 `add_axes(label_size=14)` 报 `'int' object is not subscriptable`，
`label_size='14pt'` 报 `SetWidth argument 1`。**要传 `(14, 14)`**：

```python
pl.add_axes(line_width=4, label_size=(14, 14), xlabel='X', ylabel='Y', zlabel='Z')
```

## 5. 服务器端 GPU 渲染（替代本机 CPU）

- VTK 9.7 轮子自带 `vtkEGLRenderWindow`，**无显示器也能出图**（`DISPLAY` 留空即可，日志里那条
  `bad X server connection` 会自动回落到 EGL，不影响结果）；
- 实测 1800×1000、1 万颗粒、21 帧：**5–10 s/算例**（约 0.3–0.5 s/帧），比本机 OSMesa 快一个量级；
- 安装：`python -m pip install --user --index-url https://mirrors.aliyun.com/pypi/simple pyvista`
  （服务器上 `pyvista 0.49.3 + vtk 9.7.2` 实测可用）；
- 中文字体：`fc-list :lang=zh` 有 `Noto Sans CJK SC` 就能给 matplotlib 色标用中文标签。

## 6. 收尾检查（出图后必须做）

- [ ] 色标刻度数 5–8 个、**方向竖直、不重叠**、标签带单位；
- [ ] 几何占比 ~85–95%，没有大片白边；
- [ ] 视角标注（沿哪轴、哪轴向上、是否切片）写在图上或图注里；
- [ ] 同一算例不同帧/不同算例之间，色标上限与相机构型一致，才可比；
- [ ] 并行渲染时无临时文件残留（`/tmp/_cbar*` 应为空）。
