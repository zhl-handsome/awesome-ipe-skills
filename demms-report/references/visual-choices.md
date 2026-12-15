# 可视化选型对照

一句话：**SVG 解释原理，VTK 展示结果，Plotly 分析数据，Word/PPT 正式交付。**

## 按目的选

| 目的 | 工具 | 输出 | 判断依据 |
|---|---|---|---|
| 讲清一个机理 | SVG 手绘 / HTML+KaTeX | .svg / .html | 几何可控、要标注尺寸与受力 |
| 展示真实计算结果 | ParaView / PyVista / VisRTX | PNG / MP4 / VTK | 数据量大，要保留真实几何 |
| 数据趋势与对比 | matplotlib / Plotly | SVG / PNG / HTML | 有明确 x-y 关系 |
| 交互探索 | Plotly / ECharts | HTML | 需要缩放、筛选、悬停 |
| 正式文档 | DOCX（OMML） | .docx | 需要审阅、批注、打印 |
| 汇报 | PPTX（deck-demms） | .pptx | 需要讲解、投影 |

## DEMMS 场景映射

| 场景 | 工具 | 输出 |
|---|---|---|
| Hertz / JKR 接触原理 | SVG + KaTeX | HTML / SVG |
| 烧结颈生长机理 | SVG + KaTeX（可交互） | HTML |
| 颗粒碰撞与运动 | Canvas / Three.js | HTML / 动画 |
| CUDA 并行原理、求解器调用链 | HTML + SVG | HTML |
| CPU/GPU 数据结构、邻居表 | SVG（精确坐标绘制） | SVG |
| 软件总体架构 | draw.io（保留 .drawio 源） | .drawio / SVG |
| MPI 域分解 | SVG / Canvas | HTML / GIF |
| 百万颗粒后处理 | ParaView / PyVista | VTK / PNG / MP4 |
| 三维交互式结果 | PyVista / Trame | HTML |
| 实验与仿真对比 | matplotlib | SVG / PDF |
| 参数敏感性 | Plotly / seaborn | HTML / PDF |
| 公式推导 | KaTeX / MathJax | HTML / PDF |
| 研发技术报告 | DOCX | .docx |
| 客户汇报 | PPTX | .pptx |
| 多算例验证汇总 | Python + 模板 | HTML / PDF |

## 两条硬约束

1. **不许用示意数据冒充计算结果**：原理图必须标注"示意图，非仿真结果"。
2. **矢量与位图不混用同一套字号设定**：SVG 按成稿尺寸定 `figsize`，VTK 出图按目标分辨率定相机与字号。

## 可编辑性：交付时必须同时给源

借自 `Agents365-ai/drawio-skill`（只读参考，未安装）的"保留可编辑源"原则：

| 产物 | 必须同时交付 |
|---|---|
| 架构图 / 流程图 | `.drawio`（或等效可编辑源），不能只给 PNG |
| 科研图 | 绘图脚本 `.py` + 原始数据 `.csv/.npy` |
| 示意图 / 原理图 | `.svg` 文本源（不是 PNG 截图） |
| 报告 | Markdown 主源 + 转换脚本 |

两条操作要求：

1. **增量修改，不要重画**：改图时在既有几何/布局上做局部调整（drawio 的 sync 思路），避免每次重排导致版本间无法比对。
2. **先出草稿再定稿**：先导一版低分辨率草稿人工看一眼，确认无误再出最终文件。
