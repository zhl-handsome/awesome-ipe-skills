<h1 align="center">Awesome IPE Skills</h1>

<p align="center">
  <a href="https://awesome.re"><img src="https://awesome.re/badge.svg" alt="Awesome" /></a>
  <a href="https://makeapullrequest.com"><img src="https://img.shields.io/badge/PRs-welcome-brightgreen.svg?style=flat-square" alt="PRs Welcome" /></a>
  <img src="https://img.shields.io/badge/License-MIT-blue.svg?style=flat-square" alt="License: MIT" />
</p>

<p align="center">IPE 场景下可复用的 Agent Skills 集合：内网系统操作、月报写作、PPT 配音、仿真后处理、报告导出。</p>

---

## 目录

- [什么是 Agent Skills](#什么是-agent-skills)
- [技能清单](#技能清单)
- [快速开始](#快速开始)
- [仓库结构](#仓库结构)
- [创建新技能](#创建新技能)
- [校验](#校验)
- [贡献](#贡献)
- [许可](#许可)

## 什么是 Agent Skills

Agent Skills 是可复用的指令包：一个文件夹，里面一份 `SKILL.md`（YAML frontmatter 写 `name` 和 `description`，正文写流程），可选带 `scripts/`、`references/`、`assets/`。

加载是渐进的：会话开始时模型只看到每个技能的 `name` + `description`（约 100 tokens），判断相关后才读取正文，`references/` 与 `scripts/` 再按需加载。所以一个 harness 挂几十个技能也不会撑爆上下文。

同一份技能包可在 **DeepSeek Harness (DSH)**、**Claude Code**、Claude.ai、Codex、Cursor 等支持该格式的 harness 间通用。

## 技能清单

### 办公与内网系统

- [ipe-monthly-summary](ipe-monthly-summary/SKILL.md) — 内网月度总结系统（ginn）的月报写作与发布：源稿校验 → 去 AI 腔 → 转 GBK HTML → 登录提交 → 回读核验。账号走 `GINN_USER` / `GINN_PASSWORD`，`--dry-run` 可只看不提交。
- [vpeg-wiki-summary](vpeg-wiki-summary/SKILL.md) — 内网 VPEg WiKi 月报读写：查板块与文档、读总结与附件正文、写评价或回复、把 Markdown 月报新建/更新到当月板块、上传 pptx/ppsx 与正文插图；支持多账号（`.vpeg.env` 里配 `[账号]` 块，`--as` 切换）。正文还能嵌交互图表、GLB 3D、LaTeX 公式、GenUI 组件，或调内网 agent（见 `references/rich-content.md`）。

### 演示与交付

- [ppt-narration-tts](ppt-narration-tts/SKILL.md) — 给已有 PPT 配中文旁白，交付"自动播放 + 自动翻页"的 `.ppsx`：备注清洗成口播稿 → edge-tts 逐页合成（默认云扬男声 +5%）→ 嵌入音频与计时 → 真实放映验证。需要 Windows + 本机 PowerPoint（COM）。

### 科研与仿真

- [demms-report](demms-report/SKILL.md) — DEMMS（含 CFD-DEM 耦合）算例结果分析报告：报告骨架、指标口径、图表编号、格式路由与脚本落位；同一份内容可出 Word / PPT / HTML / PDF / Markdown，并附离线 HTML 算例库与运动验证模板。
- [figure-cej](figure-cej/SKILL.md) — 科研图样式（CEJ / Powder Technology 风格）：配色、字体、轴标签、多面板排版，配 `references/` 风格清单。
- [cej-graphical-abstract](cej-graphical-abstract/SKILL.md) — 图形摘要 / TOC 图 / 封面图：1328×531 px、缩略图可读、只讲一个核心结论。
- [render-pyvista](render-pyvista/SKILL.md) — DEM/DEMMS 颗粒结果 → MP4/GIF：固定量化相机、速度矢量 glyph、轨迹线。
- [render-visrtx](render-visrtx/SKILL.md) — 光追高质量出图：ParaView 5.13 自带 VisRTX（OptiX）后端，透明底 + 厚球体 + 降噪。
- [chart-echarts](chart-echarts/SKILL.md) — 把时序/对比/占比数据转成 ECharts 配置，学术风格。
- [math-typesetting](math-typesetting/SKILL.md) — 公式与科学技术排版规范（强制）：符号、单位、正斜体、OMML/LaTeX 原生公式、渲染验收。
- [deck-demms](deck-demms/SKILL.md) — DEMMS 12 页 PPT 模板（封面/PART/云图/方程/对比/案例），母版样式与 OMML 公式。
- [docx-cn](docx-cn/SKILL.md) — 中文 Word 长文档规范：中西文字体、三线表、OMML、SEQ/REF 交叉引用、全角半角。
- [ppt-master](ppt-master/SKILL.md) — PPTX 生成/重建/美化：Brand/Style/Layout/Deck 工作区、模板填充、母版与版式复用。

### 部署与运维

- [agent-workbench-deploy](agent-workbench-deploy/SKILL.md) — 把一个"单页 Web + FastAPI"科研工作台从零生成、离线部署到无外网无 root 的 Linux 节点、再嵌进内网 wiki 板块：跨平台 wheel 仓、`venv --system-site-packages` 复用 anaconda、`ctl.sh` + `crontab @reboot` + 5 分钟保活、iframe 发布与无头浏览器验收。

更多仿真方向（参数检查、批量后处理）欢迎 PR。

## 快速开始

### 方式一：一条命令装成插件（Claude Code / DSH）

```bash
# Claude Code
/plugin marketplace add zhl-handsome/awesome-ipe-skills
/plugin install ipe-skills

# DeepSeek Harness
# 在 DSH 的插件管理里添加同名 marketplace，或直接用方式二
```

### 方式二：复制单个技能（任意 harness）

```bash
git clone https://github.com/zhl-handsome/awesome-ipe-skills.git

# Claude Code
mkdir -p ~/.claude/skills && cp -r awesome-ipe-skills/ipe-monthly-summary ~/.claude/skills/

# DeepSeek Harness
mkdir -p ~/.dsh/skills && cp -r awesome-ipe-skills/ipe-monthly-summary ~/.dsh/skills/
```

Windows（PowerShell）：

```powershell
git clone https://github.com/zhl-handsome/awesome-ipe-skills.git
Copy-Item .\awesome-ipe-skills\ipe-monthly-summary "$env:USERPROFILE\.dsh\skills\" -Recurse
```

### 方式三：下载压缩包

不想用 git 就直接下
[main.zip](https://github.com/zhl-handsome/awesome-ipe-skills/archive/refs/heads/main.zip)，解压后把需要的技能文件夹拷进 harness 的技能目录。

技能文件落地即被扫描，不需要重启 harness。

### 配置（以 ipe-monthly-summary 为例）

在**工作区**（不是技能目录）建 `.ginn.env`，并写进该工作区的 `.gitignore`：

```ini
GINN_BASE=http://192.168.1.3/ginn/   # 可省略，脚本内已内置该默认值
GINN_USER=你的账号
GINN_PASSWORD=你的密码
```

账号不入库。换环境时只改 `.ginn.env`，不必动代码。

## 仓库结构

每个技能是**根目录下的一个文件夹**，名字与 `SKILL.md` 的 `name` 完全一致：

```
awesome-ipe-skills/
├── ipe-monthly-summary/      # 内网月报
│   ├── SKILL.md
│   ├── references/
│   └── scripts/
├── ppt-narration-tts/        # PPT 配音
│   ├── SKILL.md
│   ├── references/
│   ├── scripts/
│   └── agents/
├── demms-report/             # DEMMS 结果报告
│   ├── SKILL.md
│   ├── references/           # 报告大纲、图表清单、视觉选择、HTML 算例库
│   └── scripts/              # build_report / build_gallery / pack_skill
├── vpeg-wiki-summary/        # 内网 wiki 月报读写
│   ├── SKILL.md
│   ├── references/           # 站点协议、月报格式、带旁白的 ppsx 流程
│   └── scripts/              # vpeg.py（CLI）/ vpeg_client.py
├── template-skill/           # 新技能脚手架
├── tools/validate_skills.py  # 校验器（本地与 CI 共用）
├── .claude-plugin/marketplace.json   # 插件市场清单
└── .github/workflows/validate.yml    # CI
```

## 创建新技能

```bash
cp -r template-skill my-new-skill
# 改 my-new-skill/SKILL.md 的 name / description / 流程
python tools/validate_skills.py
```

三条硬性要求：

1. `name` 与文件夹名一致，且是 kebab-case；
2. `description` 写清"做什么 + 什么时候用"，含用户会说的触发词；
3. 不写死账号密码、私钥、token。

规范细节见 [CONTRIBUTING.md](CONTRIBUTING.md)。装了 [`skill-creator`](https://github.com/anthropics/skills/tree/main/skills/skill-creator) 的话可以让模型代写。

## 校验

```bash
python tools/validate_skills.py
```

检查：frontmatter 必填字段、目录名与 `name` 一致、kebab-case、`description` 长度、相对链接是否存在、是否混入凭据（密码赋值 / GitHub token / API key / 私钥）。CI 在每次 push 与 PR 上跑同一脚本。

## 贡献

欢迎提交新技能。请先读 [CONTRIBUTING.md](CONTRIBUTING.md)：目录约定、SKILL.md 写法、安全红线、提交流程。参考实现可看 [anthropics/skills](https://github.com/anthropics/skills) 与 [ComposioHQ/awesome-claude-skills](https://github.com/ComposioHQ/awesome-claude-skills)。

## 资源

- [Agent Skills 官方仓库](https://github.com/anthropics/skills)
- [ComposioHQ/awesome-claude-skills](https://github.com/ComposioHQ/awesome-claude-skills)
- [Claude Skills 文档](https://docs.claude.com/en/docs/agents-and-tools/agent-skills/overview)

## 许可

[MIT](LICENSE)
