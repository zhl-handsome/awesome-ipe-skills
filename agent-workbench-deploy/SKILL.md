---
name: agent-workbench-deploy
description: 把一个"单页 Web + FastAPI 后端"的科研工作台 agent，从零生成、离线部署到无外网无 root 的 Linux 节点、再发布到内网 wiki 板块的完整方法。覆盖：FastAPI 单页应用骨架（ECharts/three.js 前端 + 数据适配 + 大模型工具调用）、用户态部署（anaconda 建 venv、跨平台 wheel 仓、ctl.sh + crontab + watchdog）、wiki 板块 iframe 嵌入与无头浏览器验收。触发词：部署 agent、离线部署、无外网、无 root、wheel 仓、nohup 自启、crontab 保活、watchdog、Agent 上线、把工作台放到节点上、wiki 里嵌页面、iframe 嵌入、发布到技术&技巧。
whenToUse: 用户说自己写了一个查询/可视化/预测的小服务，要放到内网节点上给同事用；或要把已有的 Web agent 嵌进内网 wiki 当一个页面；或节点的 Python/网络受限（CentOS 7、只有 2.7、无外网、无 sudo）需要离线部署时。
---

# Agent 工作台：生成、节点部署、wiki 发布

只管一类事：**一个自带前端的科研 agent（单页 Web + HTTP 后端 + 可选大模型）如何从代码走到"同事打开链接就能用"**。

不适用：纯 API/无前端的服务（部署流程可用，但跳过前端与 iframe 部分）；需要 root/systemd 的系统级服务（本技能全程用户态）；GPU/容器化部署。

一次完整交付分三段，每段都能独立交付：

| 阶段 | 入口 | 产出 |
|---|---|---|
| 生成 | [references/agent-architecture.md](references/agent-architecture.md) | 可跑的 `run.py + app/ + web/`，本地 `127.0.0.1` 可用 |
| 节点部署 | [references/node-offline-deploy.md](references/node-offline-deploy.md) | 目标机 `http://<节点>:<端口>/` 常驻，开机自启 |
| wiki 发布 | [references/wiki-publish.md](references/wiki-publish.md) | 内网 wiki 板块页 iframe 可交互，匿名可读，已验收 |

## 流程

1. **先摸目标机，再决定形态**（2 分钟，别跳）。采集：OS/glibc、可用 Python（系统包 + conda + /opt）、pip/venv/ensurepip、外网（pypi/镜像逐个 curl）、root/免密 sudo、目标端口空闲、firewalld/iptables、可用持久化手段（systemd --user / crontab / supervisor）。结论只有三种：联网直接装、离线 wheel 仓、另带便携解释器。

2. **本地把服务跑通再打包**。要求：`python run.py` 起得来；`/health` 返回体里能一眼看出数据是否加载（样本数、文件路径、模型状态）；页面无控制台报错。检查 `scripts/` 里有没有依赖绝对路径的脚本，打包时排除 `.venv/`、`data/`、`logs/`、`.git/`、`.env`。

3. **跨平台打 wheel 仓**（目标机无外网时）。关键：pip 默认按本机平台解析，必须显式 `--platform manylinux2014_x86_64 --python-version 311 --implementation cp --only-binary=:all:`，否则会漏 Linux 专属依赖（uvloop）或多拉 Windows 专属依赖（pywin32）。用 `scripts/make-wheelhouse.ps1`。

4. **目标机用户态安装**。优先复用机器上已有的 conda Python（`--system-site-packages` 继承 numpy/pandas/matplotlib，能省上百 MB 下载）；只有对版本敏感的库（如训练模型所需的 sklearn 主版本）才单独离线装。装完先做 import 自检，再起服务。

5. **常驻与保活**。无 root 时用 `nohup + pid 文件 + ctl.sh`，自启用 `crontab @reboot`，保活用 `*/5 * * * *` 再调一次 `ctl.sh start`（幂等：已在跑就跳过）。有 Windows 前端机时再加一层 `watchdog.ps1`。

6. **验收要"从别处看得到"**。本机 curl 只证明进程在，不证明端口可达（本机流量不过入站过滤）。至少做：跨网段 TCP 连通、`/health`、一个真实业务请求（`POST` 主接口）、页面无头浏览器加载 + 关键数字断言。

7. **发布到 wiki**。板块文档正文只有一段 `iframe` 指向节点地址（`?v=<版本>` 防缓存）；先建在"我的空间"验收，再发板块。板块常有"每人 N 篇"配额、slug 会被去重加后缀、学生账号删不掉板块文档——先确认这三件事再动手。验收必须带登录 cookie 用无头浏览器断言 iframe 里的应用真的初始化了。

## 输入

- 目标节点：ssh 地址与账号（要求免密或可交互登录）、可写数据盘路径、可用端口（>1024）
- 服务：仓库路径、启动命令、健康检查路径、数据体积（决定上传策略）
- wiki：站点地址、账号配置（`references/wiki-publish.md` 的脚本会读 `.vpeg.env`）、目标板块

## 失败与边界

- **不要替用户猜配额与权限**：板块投稿上限、文档删除权限、防火墙入站默认动作，都以站点/系统实际返回为准，先探测再操作。
- **不可逆操作先声明**：删文档、删空间页、重建 venv、覆盖目标目录。删板块文档通常只有管理员能操作，脚本里要显式报 403 而不是静默失败。
- **版本敏感的模型文件**：pickle/joblib 训练出的模型必须与目标机 sklearn/numpy 主版本匹配，否则反序列化报错；宁可多传一个 wheel，也不要让 base 环境"顺手"满足依赖。
- **代理与编码**：Windows 前台机的系统代理可能已失效，pip/urllib 会卡在 `getaddrinfo failed`；脚本里固定 `NO_PROXY` 直连。`.env` 用无 BOM UTF-8 写入，否则首行键名会带 `\ufeff` 导致配置静默不生效。
- **本技能不含凭据**：账号从环境变量或工作区配置文件读取，脚本只引用变量名。
