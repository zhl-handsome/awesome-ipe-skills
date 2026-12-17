# SVG 导出与校验

适用：科研图表要出矢量（网页 / PPT / 投稿附件），或需要手工/程序生成技术示意图。

## 0. 先选对格式

| 用途 | 格式 | 理由 |
|---|---|---|
| 网页、PPT 插图、可缩放示意图 | **SVG** | 文本可选、可再编辑、体积小 |
| 投稿、打印、LaTeX | **PDF** | 字体嵌入与 CMYK 更可控 |
| 展示实际仿真结果（百万颗粒、云图） | **VTK/ParaView → PNG/MP4** | 几何量太大，矢量反而不适用 |
| 数据探索、交互 | **Plotly / ECharts → HTML** | 需要缩放、悬停、筛选 |
| 正式交付 | **DOCX / PPTX** | 需要批注、审阅、统一样式 |

一句话：**SVG 解释原理，VTK 展示结果，Plotly 分析数据，Word/PPT 正式交付。**

## 1. matplotlib 出 SVG（最常用）

```python
import matplotlib as mpl
mpl.rcParams.update({
    "svg.fonttype": "none",      # 文本保留为 <text>，可编辑、可搜索
    "svg.image_inline": True,    # 位图内嵌 base64，单文件自包含
    "path.simplify": True,
    "path.simplify_threshold": 0.1,
    "savefig.bbox": "tight",
    "savefig.pad_inches": 0.02,
})
fig.savefig("fig.svg")           # 不要传 dpi，SVG 无意义
```

- **`svg.fonttype` 二选一**：`none` → 依赖收件人字体，但文本可编辑；`path` → 转轮廓，绝不掉字，但不可编辑。**投稿用 `path`，内部修改用 `none`。**
- **`figsize` 必须等于成稿尺寸**（如双栏 3.5 in、单栏 7 in）。SVG 里 1 用户单位 = 1 px，事后放大会让字号/线宽看起来变细。
- 字号按 pt 给（`fontsize=8`），但导出后渲染成 px（96 dpi 下 8 pt ≈ 10.7 px），**不要按 px 反推去调 pt**。
- 不要用 `bbox_inches='tight'` 后又手工改 `viewBox` —— 两者会打架。
- 关掉 `constrained_layout` 后手动 `subplots_adjust`，避免 tight bbox 把轴标签裁掉一点。

## 2. 手工 / 程序生成 SVG

借自 `kaankiziltug/logo-design-skill`（只读参考，未安装）的构造规范：

- **先定 `viewBox`**：整数画布（如 `0 0 1000 680`），再给 `width`/`height`；只给其中一个时按比例推。
- **坐标保留整数或 1–2 位小数**。`127.99999` 只会让文件变大、暴露没对齐。
- **逻辑分组**：`<g id="axes">`、`<g id="legend">`，便于后续单独替换。
- **闭合填充路径必须 `Z` 结尾**；挖洞用同一 `<path>` 加 `fill-rule="evenodd"`，不要用 `<mask>`。
- **主文件里避免**：`<text>`（字体依赖）、`<image>`（非矢量）、`filter`（模糊/阴影渲染不一致）、大量 `mask`/`clipPath`、编辑器元数据。
- **描边转轮廓**：最终交付把 `stroke` 展成填充轮廓，否则不同工具缩放后粗细不一致；来不及转就在交付说明里标出来。
- **渐变色**放 `<defs>` 并显式 `gradientUnits="userSpaceOnUse"`，否则换了画布尺寸渐变会漂。
- **颜色直接写在元素上**（`fill="#0F7C80"`），不要放 `<style>` 块，兼容性最好。

## 3. 技术示意图布局

借自 `Cocoon-AI/architecture-diagram-generator`（只读参考，未安装）：

- **箭头先画**（紧跟背景网格），SVG 按文档顺序绘制，后画的盖住先画的。
- 组件框用**半透明填充**时，箭头会透出来 → 在文字区垫一层不透明底色。
- **图例不要挤**：放在分组边界下方，必要时加高 `viewBox`（如 ≥560）。
- **垂直堆叠必须显式留间距**，不要指望自动排布，重叠是最常见的翻车点。
- 字号阶梯固定：组件名 12 / 副标题 9 / 注释 8 / 极小 7（px）；再小就不打印了。
- **单文件自包含**：内联 SVG，不引外部图片和字体。
- `<foreignObject>` 在 html2canvas 类导出里渲染不一致，**要导出 PNG 就别用它**。

## 4. 校验（必做三项）

1. **结构检查**：`python <本技能>/scripts/check_svg.py fig.svg`
   —— 查 `viewBox`、`<text>`/`<image>`/`filter`/`mask`/`foreignObject` 残留、坐标精度、重复 `id`、`width/height` 单位。
2. **多渲染器回验**：至少两个
   - 浏览器直接打开（Chromium）
   - `rsvg-convert -w 1600 fig.svg -o check.png` 或 Inkscape 命令行
   - 有条件的话 `xmllint --noout fig.svg` 先做良构检查
3. **栅格化比对**：把 SVG 转成 2× PNG，和 matplotlib 出的 PNG 并排看——**字号、线宽、留白是否一致**。SVG 和 PNG 看起来不一样，通常是 `figsize` 或字号单位弄错了。

## 5. 常见坑

| 现象 | 原因 |
|---|---|
| SVG 里文字变成方块/丢字 | `svg.fonttype='none'` 但收件人没字体 → 改 `path` |
| 放进 PPT 后线变得很细 | `figsize` 小于实际放置尺寸，或线宽用了 px 思路 |
| 图例/轴标签被裁掉 | `bbox_inches='tight'` 与固定 `viewBox` 冲突 |
| 文件几 MB | 内嵌了位图（`svg.image_inline=True` + 大图）或坐标精度过高 |
| Word 里显示空白 | Word 对 SVG 支持有限 → 转 EMF 或直接给 PNG/PDF |
| 箭头穿出框外 | 箭头先画、框后半透明，缺少遮底 |
