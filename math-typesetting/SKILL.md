---
name: math-typesetting
description: 数学公式与科学技术排版规范（强制）。任何文档、报告、PPT、Word、Excel、Markdown、LaTeX、HTML、PDF、SVG、图片、电子书或科学图表中出现数学公式、物理量、上下标、单位、正斜体、OMML/LaTeX 渲染需求时使用。覆盖符号与字体规范、各目标格式的原生公式实现、全文一致性、交付渲染验收。触发词：公式、数学公式、上下标、正斜体、单位、量纲、OMML、LaTeX、MathJax、KaTeX、公式渲染、科学排版。
---

# 数学公式与科学技术排版规范

总原则：**数学语义正确 → 科学排版规范 → 全文符号统一 → 原生编辑优先 → 矢量输出优先 → 实际渲染验收**。

## 何时使用

任何产物里出现数学表达式、物理量、单位、上下标时都适用：Word 报告、PPT 汇报、Excel 计算表、Markdown、LaTeX、HTML、PDF、SVG/EMF、PNG 图片、Jupyter、电子书、matplotlib/Plotly 图表。

## 四条硬规则

1. **原生公式优先**：能写 OMML 就不写图片，能写 LaTeX 就不拼文本框上下标；图片公式是最后手段，且必须留 LaTeX 源码。
2. **正斜体不能错**：变量斜体 $m$、$\rho$；向量/张量粗斜体 $\boldsymbol{v}$；常数 e/i/π 与微分算子 $\mathrm{d}t$ 正体；函数名 $\sin$ 正体；描述性下标 $T_{\mathrm{ref}}$ 正体。
3. **单位正体且留空格**：$25\ \mathrm{m/s}$、$100\ \mathrm{Pa}$。
4. **不验收等于没做**：必须打开文件看渲染结果，不能只看"生成成功"。

## 细则

- 各格式实现、符号字体对照表、常见错误、交付验收清单：`references/spec.md`（唯一可信源）。
- 其他技能里那份同名副本（各技能自己的 `references/` 下）都是它的**只读副本**，由 `scripts/sync_math_spec.py` 同步；改规范只改 `spec.md`，再跑同步。

## 边界

- 字体、三线表、交叉引用属于 `docx-cn` / `deck-demms`；本技能只管**公式与符号**。
- 图的绘制属于 `figure-cej` / `render-pyvista` 等，但图内轴标签、图例、标注必须按本技能执行。

## 本机工具链（2026-12-08 实测）

| 用途 | 工具 | 状态 |
|---|---|---|
| md → docx（OMML） | pandoc 3.14 | 已装，`D:\Users\zhl\AppData\Local\Programs\pandoc\pandoc-3.14\pandoc.exe`，已在用户 PATH |
| md → pdf（矢量） | xelatex（MiKTeX） | 已装 |
| html 公式 | KaTeX / MathJax | CDN 或本地包 |
| docx/pptx 后处理 | python-docx 1.2.0 / python-pptx 1.0.2 | 已装 |

已验证：`pandoc t.md -o t.docx` 产出的 docx 内含 `m:oMath` 与 `m:oMathPara`，无 LaTeX 残留。

## 打包与分发

用户说"打包""发给别人"时，本技能必须**自包含**——对方解压即用，不依赖我这边的其他技能。

**必含**：`SKILL.md`（`name` 必须等于目录名）、`references/` 全部、`scripts/` 全部、`VERSION`。

**必排除**：`__pycache__/`、`*.pyc`、`*.tmp`、`.git/`、试渲染产物与日志。

**必须生成 `MANIFEST.txt`**：逐文件相对路径 + 字节数 + sha256，末尾写技能名、版本与打包日期。

**五项校验**：① zip 条目数 == 文件数 + 1；② `name:` == 目录名；③ SKILL.md 提到的 `references/` 文件都在；④ 提到的 `scripts/` 都在；⑤ 无悬空引用。

**输出**：`D:\Users\zhl\Desktop\math-typesetting-<YYYYMMDD>.zip`

```bash
python C:/Users/zhl/.codex/skills/math-typesetting/scripts/pack_skill.py math-typesetting
```
