# 贡献指南

## 什么适合放进来

- 解决 IPE / 科研日常里**重复出现**的任务：月报、算例后处理、报告导出、文献整理、内网系统操作；
- 流程稳定到可以写成步骤，且失败时能被模型判定（命令返回非零、页面回读不符等）；
- 不含真实账号、密码、内网拓扑、未公开数据。

不适合：一次性脚本、纯个人偏好配置、需要人工判断的模糊任务。

## 目录约定

```
<skill-name>/          # 仓库根目录下的文件夹，不是 skills/ 子目录
├── SKILL.md           # 必需
├── references/        # 可选：长文档、协议细节、示例
└── scripts/           # 可选：可执行脚本
```

`<skill-name>` 必须与 `SKILL.md` frontmatter 的 `name` **完全一致**，且为 kebab-case（小写字母、数字、连字符）。

## SKILL.md 规范

```yaml
---
name: your-skill-name
description: 一句话说清"做什么 + 什么时候用"，建议 40~400 字，含关键触发词。
whenToUse: 可选，更具体的触发条件。
---
```

正文建议顺序：

1. **一句话定位** — 这个技能只管什么；
2. **何时使用 / 不适用** — 划清边界，避免误触发；
3. **流程** — 编号步骤，每步给出可执行命令或判断标准；
4. **输入格式** — 用户需要提供什么；
5. **失败与边界** — 常见错误、幂等性、不可逆操作要先声明。

细节原则：

- 需要展示给用户的长表格、协议说明放进 `references/`，`SKILL.md` 只留检索入口（"见 references/xxx.md"）；
- 脚本参数、退出码、幂等行为写在脚本头部 docstring，`SKILL.md` 不重复；
- 不写"要小心""请注意"这类空话，写具体判据（"回读页面必须含『登陆成功』，否则重试一次后退出"）。

## 安全红线

1. **禁止硬编码凭据**。账号密码从环境变量或工作区 `.env` 读取，示例用占位符；
2. **内网地址集中管理**。需要内置时，只在脚本顶部留一个 `DEFAULT_BASE` 常量，其余地方引用它；真实姓名与工号不入库；
3. 脚本对不可逆操作（提交、删除、发布）必须提供 `--dry-run`；
4. 日志与报错不回显密码。

`tools/validate_skills.py` 会扫描常见泄漏模式，CI 会跑。

## 提交流程

```bash
cp -r template-skill my-new-skill
# 编辑 my-new-skill/SKILL.md
python tools/validate_skills.py
git checkout -b feat/my-new-skill
git add my-new-skill
git commit -m "feat: add my-new-skill"
git push origin feat/my-new-skill
```

PR 描述里请写：解决什么问题、触发词是什么、有没有依赖外部系统、失败时怎么表现。

## 版本与兼容

技能没有独立版本号，跟随仓库 `main`。破坏性改动（改 `name`、改脚本参数）请在 PR 标题加 `!` 并在描述里写明迁移方式。
