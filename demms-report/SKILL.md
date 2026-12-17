---
name: demms-report
description: DEMMS 仿真结果分析报告（内容层）。把 DEMMS（含 CFD-DEM 耦合）算例结果整理成技术报告、验证报告、性能对比报告，或把同一份内容导出 Word / PPT / HTML / PDF / Markdown 时使用。负责报告骨架、指标口径、图表编号、格式路由与脚本落位。触发词：DEMMS 报告、仿真报告、后处理报告、结果分析、出报告、算例总结、导出 Word/PPT/HTML/PDF。
---

# DEMMS 结果分析报告（内容层）

本技能负责内容与结构，并提供离线 HTML 验证算例库模板。排版交给格式层技能，公式交给 `math-typesetting`。

## 何时使用

- 把一批算例结果（`run/`、`*.vtk`、`*.log`、CSV）整理成可交付的报告
- 同一份内容要同时出 Word、PPT、HTML、PDF、Markdown
- 需要统一的图表编号、指标口径、结论写法

不适用：单纯画一张图（用 `figure-cej`）、单纯改一份已有 Word（用 `docx-cn`）、单纯做 PPT（用 `deck-demms`）。

## HTML 算例库与运动验证

当用户要 HTML 验证报告、批量算例、参数扫描或运动 GIF 时，先读 `references/html-gallery.md`，用 `scripts/build_gallery.py` 生成离线可筛选、可切换、可重播的报告。动态结果使用真实全程运动，时程图单列。逐变体保留物理判据、异常与数据链接。七章内容可分布于卡片及配套 Markdown 说明。

## 工作流

1. **点料**：列出结果的来源目录、时间步范围、可用物理量，写成一张"数据来源表"（见 `references/report-outline.md`）。
2. **定指标**：从表里挑出必须进报告的量的清单（每个量要写清：符号、单位、取法、样本范围）。
3. **出图**：按图表清单绘图，图内轴标签/单位遵守 `math-typesetting`，样式遵守 `figure-cej`。
4. **正文**：按报告骨架写章节，每个结论必须能追到某张图/某个数。
5. **输出**：按目标格式走路由表（见下），生成后**打开看渲染结果**。
6. **清理**：中间脚本与试渲染产物按 `references/report-outline.md` 的约定收尾。

## 报告骨架

固定七章，缺章要写明原因：

1. 算例与模型（几何、粒径、材料、边界）
2. 数值设置（时间步、网格、耦合频率、并行规模）
3. 验证与合理性检查（质量守恒、能量守恒、与实验/文献对比）
4. 结果分析（云图、时程、统计分布）
5. 性能（单步耗时、GPU 利用率、并行效率）
6. 结论（3–5 条，可量化）
7. 附录（参数表、文件清单、复现命令）

详细要点见 `references/report-outline.md`。

## 输出路由

| 目标 | 做法 | 注意 |
|---|---|---|
| **Markdown** | 直接写 `.md`，公式用 `$...$` / `$$...$$` | 主源，其他格式都由它派生 |
| **DOCX** | `scripts/build_report.py --to docx`（pandoc，公式自动转 OMML） | 生成后用 `docx-cn` 规范做字体/三线表/交叉引用修整 |
| **PDF** | `scripts/build_report.py --to pdf`（pandoc + xelatex） | 中文需 `-V CJKmainfont`，矢量公式 |
| **HTML 算例库** | `scripts/build_gallery.py` + JSON 清单 | 交付 HTML、说明与本地证据目录 |
| **HTML 长文** | `scripts/build_report.py --to html`（pandoc + KaTeX） | 交付离线版时把 KaTeX 本地化 |
| **PPTX** | 走 `deck-demms` 模板：md → 抽要点 → 按 12 页页序填 | **不能自动转换**，必须做内容压缩与选页 |
| **SVG** | 每张图单独用 matplotlib `savefig('*.svg')` | 不把整页转 svg |

原则：**一份 md 主源，派生所有格式**；任何格式里出现的公式与符号，一律遵守 `math-typesetting`。

## 格式层技能路由

| 需求 | 技能（目录名 = name） |
|---|---|
| 静态科研图（matplotlib，CEJ 风格） | `figure-cej` |
| 图形摘要 / TOC 图 | `cej-graphical-abstract` |
| 交互式 Web 图表 | `chart-echarts` |
| DEM 粒子动画（PyVista） | `render-pyvista` |
| 光追渲染（VisRTX） | `render-visrtx` |
| DEMMS 模板 PPT | `deck-demms` |
| 改造已有 PPT | `ppt-master` |
| 中英文 Word 排版 | `docx-cn` |
| 公式与符号 | `math-typesetting` |

## 脚本落位（强制）

- 本项目生成的所有脚本放 `<项目根>/tool/`，不要散落在根目录。
- 一个任务一个子目录：`tool/<task-name>/`，里面含 `README.md`（写清输入、输出、运行命令）。
- 产物与脚本分离：脚本在 `tool/`，产物在 `out/` 或 `report/`，中间件在 `tmp/` 且任务结束即删。
- 复用已有脚本时不要复制一份改，直接加参数。

## 质量门禁

交付前逐项确认：

- [ ] 每条结论都有对应图/表/数字支撑，没有"看起来""大概是"
- [ ] 图表编号连续、正文引用与图题一致
- [ ] 同一物理量全文符号与单位统一
- [ ] 公式为原生对象或矢量（`math-typesetting` 清单已过一遍）
- [ ] 三种以上格式输出时，内容一致（数字、图号、结论不漂移）
- [ ] 目标机器上实际打开过生成文件
- [ ] 中间件已清理，脚本已收进 `tool/`

## 离线 HTML 算例页 / 交互结果（本机实践）

交付给用户看时：`report/examples/<case>/index.html` 单文件（图片 base64 内嵌，双击离线可看），
按七章骨架压缩版 —— 1 算例配置表 → 2 结果可视化（VisRTX 动画 gif + 末帧 + 时程）→ 3 定量表 → 6 结论。

**交互式末帧**用 three.js 单文件 HTML（`render-visrtx/viewer/make_viewer.py`）：

- **`InstancedMesh` + `SphereGeometry`**，全量颗粒、每颗粒真实 radius、`setColorAt` 速度 turbo 着色；
  不要用"合并几何 + 抽稀"的 GLB（丢密度、体积大）；
- 数据紧凑：`Float32Array` → base64 内嵌（pos/rad/speed），10000 颗 ≈ 4 MB；
- 壁面 STL 取原始字节 base64，手写 binary/ASCII 解析（classic three.js 无 `STLLoader`）；
- `OrbitControls` 阻尼/自动旋转/重置，白底 + HemisphereLight + 两盏方向光；
- 生成后**必须无头浏览器截图**（Playwright）并把截图给用户看，再交付。

**定量图只画真数据**：`summary.csv` 不能拿"末帧 + 首帧占位 0"充当时程——
要么回传全量帧真算时程（N、平均速度、总动能），要么在页面写"末帧指标"而不是画曲线。

**三维渲染**见 `references/render-pitfalls.md`（色标烘焙、相机设两次、斜视投影、Xvfb 屏幕限制等 6 个硬坑）。

## 打包与分发

用户说"打包""发给别人""放桌面"时，本技能必须**自包含**——对方解压即用，不依赖我这边的其他技能。

**必含**

- `SKILL.md`（frontmatter 的 `name` 必须等于目录名）
- `references/` 全部
- `scripts/` 全部
- `VERSION`（若存在）
- `assets/` 全部（若存在；缺一个大文件，技能基本就废了）

**必排除**

- `__pycache__/`、`*.pyc`、`*.tmp`、`.git/`
- 试渲染产物、临时 md、日志

**必须生成 `MANIFEST.txt`**：逐文件相对路径 + 字节数 + sha256，末尾写技能名、版本与打包日期。

**五项校验（缺一不可）**

1. `zip.testzip()` 通过，条目数 == 文件数 + 1（MANIFEST）
2. 解开后 `SKILL.md` 的 `name:` == 目录名
3. `references/` 里被 SKILL.md 提到的文件都在
4. `scripts/` 里被 SKILL.md 提到的脚本都在
5. 解压后不出现悬空引用（指向本机路径或其他技能的文件）

**输出**：`D:\Users\zhl\Desktop\<技能名>-<YYYYMMDD>.zip`

一条命令完成收集、MANIFEST、校验：

```bash
python C:/Users/zhl/.codex/skills/demms-report/scripts/pack_skill.py demms-report
python C:/Users/zhl/.codex/skills/demms-report/scripts/pack_skill.py demms-report math-typesetting

# 连同配套格式技能打成一个套装包（unzip 后 8 个目录）
python C:/Users/zhl/.codex/skills/demms-report/scripts/bundle_skill_kit.py
```

## 选型：什么时候用 SVG / VTK / Plotly / Word / PPT

先定表达目的，再选工具，不要所有东西都用 HTML+SVG：

- **解释原理**（接触模型、烧结颈生长、邻居表结构、MPI 域分解）→ SVG / HTML + KaTeX
- **展示实际计算结果**（百万颗粒、云图、流线）→ VTK / ParaView / PyVista → PNG / MP4
- **分析数据**（时程、分布、敏感性）→ Plotly / matplotlib → SVG / PNG
- **正式交付**（报告、汇报）→ DOCX / PPTX

完整对照表（含 DEMMS 场景逐条映射）见 `references/visual-choices.md`。

## 按模型的图清单
写某一类物理模型（热辐射、烧结、破碎、静电、传热）的报告时，先读
eferences/figure-checklist-by-model.md\：那里按「必画 / 验证 / 机理示意 / 按模型追加 / 性能」给出清单，
并标明每张图的色带与 clim 要求。

## 跨平台（Windows / Linux / WSL）

脚本一律用 `os.path` 与环境变量，不含 Windows 专属假设：

| 项 | Windows | Linux / WSL |
|---|---|---|
| 打包输出目录 | `D:\Users\zhl\Desktop` | `~/Desktop`（不存在则 `~`），可用 `KIT_OUT` 覆盖 |
| pandoc | 已装 `...\pandoc.exe` | 走 `shutil.which("pandoc")`，需 `apt install pandoc` |
| 中文 PDF | 默认 `Microsoft YaHei` | 自动挑 `Noto Sans CJK SC`（需 `fonts-noto-cjk`） |
| 控制台编码 | GBK，脚本内已 reconfigure 为 utf-8 | 原生 UTF-8 |

Linux 首次使用先跑：

```bash
sudo apt install pandoc fonts-noto-cjk ffmpeg
python3 -c "import docx, pptx, matplotlib, PIL, numpy; print('py-ok')"
which pandoc xelatex ffmpeg; fc-list :lang=zh | head -3
```
