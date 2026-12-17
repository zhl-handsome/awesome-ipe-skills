---
name: cej-graphical-abstract
description: >-
  CEJ / Elsevier (Chemical Engineering Journal) 图形摘要 (Graphical Abstract / TOC 图 / 封面图)。
  单张自包含的横向示意图或流程图，1328×531 px（2.5:1，≥300 dpi），缩略图（500×200 px）下可读，
  只讲一个核心结论。面向 DEM/CFD、化工、颗粒/流体力学方向论文。复用 figure-cej 的配色与字体规则。
---

# CEJ Graphical Abstract Skill

画一张 **Chemical Engineering Journal / Elsevier** 风格的图形摘要。它不是正文数据图
（那是 [[figure-cej]] 的职责），而是一张**自包含、无图注、缩略图可读**的单图——读者在
ScienceDirect 的目录/检索结果里只看一眼就要抓住这篇论文的**一个**核心结论。

## 一条铁律：缩略图可读

Elsevier 会把图形摘要缩放到 **500 × 200 px** 的窗口里展示。这意味着：

- 你在屏幕上看 100% 时"刚好能看清"的字，缩到缩略图后必然糊掉。
- **每次导出后，把图缩到 500 × 200 px 再看一眼**，能否 3 秒内读出结论？读不出就重做。
- 字号要大（相对画布）、文字要少、元素要少、对比要强。

## 与 figure-cej 的分工

| | `figure-cej` | `cej-graphical-abstract` |
|---|---|---|
| 目的 | 支撑正文论点，可多面板、可数据密集 | 一句话卖点，单图、少字、强示意 |
| 画布 | 90/140/190 mm 竖/横皆有 | **2.5:1 横向**，1328×531 px |
| 图注 | 依赖图注解释 | **无图注，自包含** |
| 数据 | 曲线、云图、力链等定量证据 | 以示意图/流程为主，数据仅点缀 |
| 字体 | Arial 7–9 pt | Arial，字号按缩略图可读定（约 2–3× 正文） |
| 导出 | PDF/EPS 矢量优先 | PNG/TIFF 位图优先（或 PDF 矢量） |

正文数据图 → `figure-cej`；目录/封面/宣传图 → 本 skill。

## 先写一句话故事（contract）

动手前用一句话定死卖点，再决定画什么、不画什么：

```text
核心结论（一句话带动词）:
    "增大转速把稳态持料量从 6.2 kg 降到 3.8 kg"  ← 好
    "转速对持料量的影响"                          ← 差（无结论）
画布:  1328 × 531 px，2.5:1 横向
布局原型:  流程 / 示意图+结果 / 前后对比 / 机理级联 / 结果拼贴
左→右阅读主线:  （3~5 个节点，箭头串联）
文字预算:  ≤ 20 个词（含化学式/单位）
颜色:  1 中性 + 1~2 信号色，复用 CEJ 配色
```

没有结论就不画——先把结论逼出来，再谈美观。

## 布局原型（详见 references/layout-archetypes.md）

1. **流程** A → B → C（化工最常用：进料 → 装置 → 产物/指标）
2. **示意图 + 结果**（左 2/3 装置/原理示意图，右 1/3 一张关键结果）
3. **前后对比**（同装置两个工况并排，箭头标变化方向）
4. **机理级联**（多步反应/传递路径，箭头串联）
5. **结果拼贴**（1 张核心结果大图 + 2~3 张小图）

## Python quick-start

后端固定为 **Python / matplotlib**（与 `figure-cej` 同源），不设 Python/R 门控。

```python
import matplotlib as mpl
import matplotlib.pyplot as plt

mpl.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
    "mathtext.fontset": "custom",
    "mathtext.rm": "Arial", "mathtext.it": "Arial:italic", "mathtext.bf": "Arial:bold",
    "svg.fonttype": "none", "pdf.fonttype": 42, "ps.fonttype": 42,
    "figure.facecolor": "white", "savefig.facecolor": "white",
})

from matplotlib.patches import FancyArrowPatch, Rectangle, FancyBboxPatch

def ga_canvas(dpi=300):
    """2.5:1 横向画布，命中 Elsevier 最小尺寸 1328×531 px @ 300 dpi。"""
    fig = plt.figure(figsize=(1328/300, 531/300), dpi=dpi)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 100); ax.set_ylim(0, 40)   # 100:40 = 2.5:1
    ax.set_aspect("equal"); ax.axis("off")
    return fig, ax
```

完整辅助函数（`add_box` / `add_arrow` / `add_label` / `place_image` / `save_ga`）见
`references/api.md`。

## 默认操作立场

- **只讲一个结论**。想塞进三个卖点的图形摘要，等于没有卖点。
- 白底、Arial、CEJ 克制配色（复用 `figure-cej` 的 `CEJ_CATEGORICAL`），禁 `jet`/彩虹。
- **文字是图的补充，不是图的主体**。能用图形（箭头、图标、结构）表达就少写字。
- 读序清晰：左→右或上→下，箭头方向一致，无歧义。
- **图内不写 "Graphical Abstract" 标题**、不写作者名、不写期刊名、不写图号（Elsevier 明文禁止）。
- 缩略图测试是硬门槛，不是建议。

## When to load

- "图形摘要" / "图文摘要" / "Graphical Abstract" / "TOC 图" / "目录图" / "封面图"。
- 为一篇 DEM/CFD、化工、颗粒、流体力学论文做单张宣传图。
- 把一篇文章的核心结论压缩成一张自包含示意图。

## When NOT to load

- 正文的多面板数据图、定量证据 → 用 `figure-cej`。
- Illustrator / Figma / PPT 优先的排版 → 本 skill 是 matplotlib 代码方案。
- 交互式 / web-first 可视化（Plotly、Altair、Bokeh）。

## Related files

| 文件 | 何时读 |
|---|---|
| [references/spec.md](references/spec.md) | 核对 Elsevier 官方尺寸/格式/字体硬性要求 |
| [references/layout-archetypes.md](references/layout-archetypes.md) | 选布局原型、看每种原型的节点安排 |
| [references/composition.md](references/composition.md) | 视觉层级、箭头、留白、配色、字号的量化规则 |
| [references/api.md](references/api.md) | 画布、方框、箭头、文字、贴图、导出的 matplotlib 代码 |
| [references/qa-contract.md](references/qa-contract.md) | 交付前 QA：缩略图测试、字数、尺寸、自包含检查 |

## 数学公式（强制）

本节是 `math-typesetting` 的落地摘要；完整细则见同目录
`references/math-typesetting.md`（本 skill 自带的只读副本，勿手改）。

- 公式一律用目标格式的**原生对象**：DOCX/PPTX → OMML；MD → `$...$`；HTML → KaTeX/MathJax。禁止截图、禁止文本框拼上下标。
- 变量斜体、向量/张量粗斜体；常数 e/i/π、微分算子、函数名、描述性下标、单位一律正体。
- 数值与单位之间留空格：`25 m/s`、`100 Pa`。
- 交付前必须打开文件确认渲染：无乱码、无缺字、上下标正确、不溢出、无未渲染的 LaTeX 残留。
