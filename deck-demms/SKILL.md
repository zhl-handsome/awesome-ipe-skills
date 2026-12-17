---
name: deck-demms
description: "Create a presentation using the DEMMS PPT template and its retained reference file. Use when the user selects this template, names DEMMS PPT, or explicitly invokes $deck-demms. 用该模板制作 DEMMS 产品发布、技术方案与项目汇报型演示文稿。12 页：封面、PART、数据集（参数表+多工况云图）、PiFPM 方程约束（OMML）、效率评估表、方法三栏、控制方程（OMML）、商软对比、三个案例页、结尾；标题栏统一为 DEMMS 母版样式，中文微软雅黑、西文 Times New Roman，公式为 OMML 原生对象。"
---

# DEMMS PPT

Create a presentation from this template. Keep the reference file unchanged.

## Workflow

1. Read `artifact-template.json` and resolve its paths relative to this skill directory.
2. Load [@presentations](plugin://presentations@openai-primary-runtime) and invoke its reference/template workflow with the retained file.
3. Treat the user's prompt and available sources as the content input. Do not invent facts merely to fill a template slot.
4. Clone or import the reference instead of replacing its visual system with generic defaults.
5. Render and verify the finished presentation, then return the final artifact.

## Fidelity

Preserve source slides, layouts, masters, typography, geometry, images, charts, tables, and recurring slide chrome.

User instructions control requested content and explicit deviations. The retained reference controls layout and formatting where the user has not requested a change.

## 字号规范（Type scale）

所有新建页、复制页改内容时，一律按下表取值；母版未覆盖的元素也要手动指定，
不要沿用被替换内容的旧字号。

| 层级 | 字号 | 说明 |
|---|---|---|
| 页面大标题 | 沿用母版（32 pt 粗体） | 深蓝 #103E8D；不要手动改字号/字重，与模板一致 |
| 正文 | 16 pt | 全部说明段、三栏要点、案例描述 |
| 图表标题/标注 | 13 pt 粗体 | 红色小标题（"真实粒径 0.58 mm…"、"60 根轨迹…"）、灰色图注 |
| 表格正文 | 12.5–13 pt | 表格不跟正文同号，否则 8 行内容会顶出页面 |
| 关键数字 | 22–26 pt | 17.6 m/s、423 Pa 这类 |
| 页眉小标/页脚 | 11 / 10 pt | 保持弱化 |

配套规则：

- 字号和颜色一起给：标题沿用母版 #103E8D、红色小标 #972832、图注灰 #7F7F7F、正文 #404040。
- 正文 16 pt 时单栏宽度不超过约 330 pt（≈20 个汉字/行），行距 1.15–1.25；
  放不下先删字或拆栏，**不要缩字号**。
- 表格每页最多 8 行（含表头），超出拆页或精简行；表头 13 pt 粗体、正文 12.5–13 pt。
- 关键数字 22–26 pt，单位另起 13 pt，不要写成同一个字号。
- 公式行 13 pt、编号 (1)(2)… 11 pt 灰；公式必须 OMML 原生对象。

## 数学公式（强制）

本节是 `math-typesetting` 的落地摘要；完整细则见同目录
`references/math-typesetting.md`（本 skill 自带的只读副本，勿手改）。

- 公式一律用目标格式的**原生对象**：DOCX/PPTX → OMML；MD → `$...$`；HTML → KaTeX/MathJax。禁止截图、禁止文本框拼上下标。
- 变量斜体、向量/张量粗斜体；常数 e/i/π、微分算子、函数名、描述性下标、单位一律正体。
- 数值与单位之间留空格：`25 m/s`、`100 Pa`。
- 交付前必须打开文件确认渲染：无乱码、无缺字、上下标正确、不溢出、无未渲染的 LaTeX 残留。
