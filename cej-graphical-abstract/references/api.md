# API Reference — Graphical Abstract (CEJ)

可复用的 matplotlib 组合代码。风格规则见 `composition.md`，官方尺寸见 `spec.md`。
本文件自包含（配色内联复制自 `figure-cej`），不依赖其它 skill 文件。

---

## 常量

```python
# 配色（同 figure-cej）
CEJ_CATEGORICAL = ["#1F4E79", "#E67E22", "#2E8B57", "#B03A2E", "#6C3483"]
NEUTRAL  = "#4D4D4D"
GEOMETRY = "#9A9A9A"
UP, DOWN = "#2E9E44", "#E53935"
INK      = "#000000"

# 画布：Elsevier 最小尺寸 1328×531 px @ 300 dpi，2.5:1 横向
GA_W_IN = 1328 / 300   # 4.427 in
GA_H_IN = 531 / 300    # 1.770 in
```

---

## 画布

```python
import matplotlib.pyplot as plt

def ga_canvas(dpi=300):
    """2.5:1 横向画布，命中 1328×531 px。返回 (fig, ax)，ax 用逻辑坐标 100×40。"""
    fig = plt.figure(figsize=(GA_W_IN, GA_H_IN), dpi=dpi)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 40)          # 100:40 = 2.5:1
    ax.set_aspect("equal")
    ax.axis("off")
    return fig, ax
```

---

## 元素

```python
from matplotlib.patches import FancyArrowPatch, Rectangle, FancyBboxPatch

def add_box(ax, x, y, w, h, text, fc="white", ec=INK, lw=1.2, fs=11,
            tc=INK, weight="bold", rounded=False):
    """节点方框。rounded 全图统一二选一。"""
    if rounded:
        patch = FancyBboxPatch((x, y), w, h,
                               boxstyle="round,pad=0.4,rounding_size=1.0",
                               fc=fc, ec=ec, lw=lw)
    else:
        patch = Rectangle((x, y), w, h, fc=fc, ec=ec, lw=lw)
    ax.add_patch(patch)
    ax.text(x + w/2, y + h/2, text, ha="center", va="center",
            fontsize=fs, color=tc, fontweight=weight, family="Arial")


def add_arrow(ax, p0, p1, color=INK, lw=1.8, style="-|>", ms=14):
    """主线箭头，水平/垂直。"""
    a = FancyArrowPatch(p0, p1, arrowstyle=style, mutation_scale=ms,
                        color=color, lw=lw)
    ax.add_patch(a)


def add_label(ax, x, y, text, fs=11, color=INK, weight="bold",
              ha="center", va="center", rotation=0):
    """自由文字（结论强调等）。"""
    ax.text(x, y, text, fontsize=fs, color=color, fontweight=weight,
            ha=ha, va=va, rotation=rotation, family="Arial")


def add_particles(ax, x, y, w, h, n=40, color=GEOMETRY, s=6, seed=0):
    """灰色颗粒堆占位（DEM 示意），画在 [x,x+w]×[y,y+h] 内。"""
    import numpy as np
    rng = np.random.default_rng(seed)
    xs = rng.uniform(x, x + w, n)
    ys = rng.uniform(y, y + h, n)
    ax.scatter(xs, ys, s=s, color=color, linewidths=0, zorder=2)
    ax.add_patch(Rectangle((x, y), w, h, fill=False, ec=INK, lw=1.0))


def place_image(ax, x, y, w, h, img_path):
    """贴一张结果小图（先经 figure-cej 出图），四周加细框。"""
    img = plt.imread(img_path)
    ax.imshow(img, extent=[x, x + w, y, y + h], zorder=0)
    ax.add_patch(Rectangle((x, y), w, h, fill=False, ec=INK, lw=1.0))
```

---

## 导出

```python
def save_ga(fig, stem, dpi=300):
    """导出图形摘要。位图 TIFF/PNG 首选，PDF 供矢量投稿。"""
    fig.savefig(f"{stem}.tiff", dpi=dpi, bbox_inches="tight", facecolor="white")
    fig.savefig(f"{stem}.png",  dpi=dpi, bbox_inches="tight", facecolor="white")
    fig.savefig(f"{stem}.pdf",  bbox_inches="tight", facecolor="white")
    plt.close(fig)
```

- `dpi=300` 命中最小尺寸；要裁切余量改 `dpi=600`（同比例放大）。
- 导出后**务必做缩略图测试**（缩到 500×200 px 再读），见 `qa-contract.md`。

---

## 最小可用示例（流程原型）

```python
import matplotlib as mpl
mpl.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
    "svg.fonttype": "none", "pdf.fonttype": 42, "ps.fonttype": 42,
    "figure.facecolor": "white", "savefig.facecolor": "white",
})

fig, ax = ga_canvas()

add_box(ax, 4, 16, 22, 8, "Feed\nQ = 15 t/h")
add_arrow(ax, (27, 20), (37, 20))
add_box(ax, 38, 12, 26, 16, "Rotating separator\nN = 12 rpm")
add_arrow(ax, (65, 20), (75, 20))
add_box(ax, 76, 16, 20, 8, "Holdup\n6.2 kg", fc="#FDEBD0", ec="#E67E22", tc="#B03A2E")

add_label(ax, 86, 32, "N↑ → holdup ↓", fs=13, color="#B03A2E")
save_ga(fig, "ga_example")
```

---

## 校验规则

- `ga_canvas`：坐标比例恒为 2.5:1；改 `xlim/ylim` 必须保持该比。
- `place_image`：贴图前先确认结果小图已去轴、去网格、留单位。
- `save_ga`：TIFF/PNG 用 `dpi≥300`；PDF 无需 dpi。

## 约定

- 输出到 `./ga/` 或用户给定路径；`save_ga` 不建目录，调用前 `os.makedirs`。
- 无头/批处理：`matplotlib.use("Agg")` 后再 `import matplotlib.pyplot`。
- 导出后 `plt.close(fig)` 释放内存。
- 一张图形摘要只一个结论；元素多、字多、主路径分叉都是返工信号。
