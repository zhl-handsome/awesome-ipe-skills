# Colormaps

## 1. Sequential (continuous non-negative magnitudes)

Priority order:

1. `viridis` — default; perceptually uniform, CVD-safe, grayscale-robust
2. `cividis` — when CVD safety must be maximal / blue-yellow axis preferred
3. `plasma` — when more perceived contrast across mid-range is needed

Not defaults: `jet`, `rainbow`, `nipy_spectral`, `hsv` — perceptually
non-uniform (bands appear where data is smooth), not CVD-safe.

**DEMMS 约定（已确认）**：连续场云图（DEM/CFD 结果面板）默认用 ParaView 的
**Rainbow Uniform（Blue to Red）**，锚点见 §6.1；需要两端深蓝/深红时用 **Jet**。
要求与 ParaView 截图、客户既有材料**完全一致**，不用 turbo、不用 viridis。
配套要求：colorbar 刻度 + 等值线；且**不得**用于有零基准的发散量（见 §2）。

**适用范围**：不只 matplotlib。PyVista / VisRTX / ParaView 出图同样用这套锚点
（见 `render-pyvista` 的"标量着色"一节），保证同一报告里所有云图颜色一致。

## 2. Diverging (signed quantities)

For difference maps, deviations, signed velocities, positive/negative error:

- blue → white → red (`RdBu_r`, `bwr`, or `coolwarm` — prefer `RdBu_r`),
- ZERO-CENTERED: `TwoSlopeNorm(vcenter=0, vmin=-M, vmax=+M)` with
  symmetric M = max|value| across ALL compared panels.
- Neutral middle must be white/light neutral (gray middles read as data).

## 3. Same-normalization across panels (hard rule recap)

Same quantity in sibling panels ⇒ same cmap + same vmin/vmax + one shared
colorbar (dem-cfd.md §3). Compute the range over ALL panels, then plot.

```python
vmin = min(f.min() for f in fields)
vmax = max(f.max() for f in fields)
norm = mpl.colors.Normalize(vmin=vmin, vmax=vmax)
for ax, f in zip(axes, fields):
    im = ax.pcolormesh(X, Y, f, cmap="viridis", norm=norm, ...)
fig.colorbar(im, ax=axes, label="Temperature (K)")
```

## 4. Categorical color ≠ colormap

Discrete series use the classic engineering palette (style-guide.md §7),
never a sampled colormap gradient (which implies ordering that categorical
series don't have). Ordered discrete levels (bin index, size class) may use
an ordered subset of a sequential map (e.g. 4 steps of viridis, dark→large).

## 5. Colorbar mechanics

- Label: variable + unit, mandatory.
- 4–6 ticks; use a `FormatStrFormatter`/`ScalarFormatter` so numbers read
  cleanly; switch to scientific notation above ~10⁴ or below ~10⁻².
- Thin frame (≈ 1 pt); tick direction consistent with the figure.
- For a diverging bar, include the 0 tick explicitly.

## 6. 固定彩虹色带（ParaView 对齐）

DEMMS 默认用下图 **① Rainbow Uniform**；需要深蓝/深红端点时用 **② Jet**；
印刷偏柔和时用 **③ Desaturated**。**④ viridis 仅作对照，不用于云图**：

![ParaView 彩虹色带](assets/pv_colormaps.png)

### 6.1 锚点定义

| 预设 | 锚点（0 / 0.25 / 0.50 / 0.75 / 1.0） | 说明 |
|---|---|---|
| **Rainbow Uniform**（Blue to Red） | `#0000FF` `#00FFFF` `#00FF00` `#FFFF00` `#FF0000` | HSV 色相 240°→0°、S=1、V=1 |
| **Jet** | `#000080` `#0000FF` `#00FFFF` `#FFFF00` `#FF0000` `#800000` | MATLAB jet，两端深蓝/深红 |
| **Rainbow Desaturated** | `#215F9A` `#7FC9E8` `#67A967` `#E8D96A` `#B34242` | 低饱和版本，印刷更柔和 |

### 6.2 matplotlib 实现

```python
from matplotlib.colors import LinearSegmentedColormap

# ParaView "Rainbow Uniform" / "Blue to Red Rainbow"
PV_RAINBOW = LinearSegmentedColormap.from_list("pv_rainbow", [
    (0.00, "#0000FF"), (0.25, "#00FFFF"), (0.50, "#00FF00"),
    (0.75, "#FFFF00"), (1.00, "#FF0000")], N=256)

# ParaView "Jet"（与内置 jet 基本一致；要严格对齐用 6 锚点）
PV_JET = LinearSegmentedColormap.from_list("pv_jet", [
    (0.000, "#000080"), (0.125, "#0000FF"), (0.375, "#00FFFF"),
    (0.625, "#FFFF00"), (0.875, "#FF0000"), (1.000, "#800000")], N=256)

ax.pcolormesh(X, Y, field, cmap=PV_RAINBOW, norm=norm, shading="auto")
```

### 6.3 与 ParaView 截图对齐的检查

取 ParaView colorbar 上 0 / 0.25 / 0.50 / 0.75 / 1.0 五处像素颜色，与
6.1 的锚点逐个比对（每通道容差 ±5/255）。对不上通常是：

- ParaView 用的是 `Rainbow Desaturated`，不是 `Rainbow Uniform`；
- 数据范围被自动重标定（`Rescale to Data Range`）后色带被拉伸；
- 用了对数标定（`Map Scalars → Use Log Scale`），此时 matplotlib 要配 `LogNorm`。

### 6.4 配套硬要求（彩虹色带必须配）

| 要求 | 原因 |
|---|---|
| colorbar 有刻度 + 变量名 + 单位 | 彩虹色带本身不携带数量线索 |
| 至少 11 级离散，或叠加等值线 | 平滑数据在 rainbow 上会出现"假条带" |
| 同一物理量跨面板共用 `vmin/vmax` 与同一个 colorbar | 否则颜色不可比 |
| **发散量禁用**（温差、正负速度、误差） | 0 处应有中性色，rainbow 的绿色会被误读 |
| 黑白打印另给一版 | rainbow 转灰度会塌成几段，需加等值线或换亮度单调色带 |

### 6.5 不采用 turbo / viridis 的原因

`turbo`、`viridis` 在感知上确实更均匀，但**与 ParaView 出图对不上**：
同一份报告里若既有 ParaView 渲染又有 matplotlib 曲线云图，颜色会被看成两套量纲。
本项目的硬约束是"客户看到的就是 ParaView 的那条彩虹"，因此：

- 云图 / 场量 → ① Rainbow Uniform（默认）或 ② Jet；
- 一般连续量（非场量：曲线热力图、敏感性矩阵）→ 仍可用 `viridis`；
- 需要在两者间核对时，用 `scripts/compare_colormap.py` 做取色比对（见 6.6）。

### 6.6 取色比对脚本

```bash
# 1) 你的 matplotlib 图 vs 内置预设锚点
python C:/Users/zhl/.codex/skills/figure-cej/scripts/compare_colormap.py my_cbar.png \
       --preset rainbow_uniform

# 2) 你的图 vs ParaView 直接导出的 colorbar 条带（整条对比 256 个采样点）
python .../compare_colormap.py my_cbar.png --ref pv_cbar.png --curve
```

输出每个锚点位置的期望 hex / 实测 hex / 每通道偏差，超过 `--tol`（默认 ±5/255）判 FAIL。
脚本会自动判断色带是横向还是纵向（看哪条边更长），沿中线采样。
