---
name: ipe-monthly-summary
description: 内网月度总结系统（http://192.168.1.3/ginn/）的月报写作与发布。把一份 Markdown 月报源稿校验、去掉 AI 腔、转成系统编辑器可用的 HTML，然后登录系统新建或更新当月记录、上传配图、提交后回读核验。触发词：月度总结、月报、工作总结、提交月报、发布到 ginn、把这个月总结交了。
whenToUse: 用户要写、改、润色或提交月度总结，或需要登录 ginn（http://192.168.1.3/ginn/）的「月度总结」模块时。
---

# ipe 月度总结

这个技能只管一个系统：内网 `ginn`（http://192.168.1.3/ginn/）的月度总结模块。系统是 2018 年的 PHP（Apache 2.2 + PHP 5.3，页面 `charset=gbk`），没有 API，只能按它的表单协议提交。

一次完整流程三步，前两步不联网：

1. `scripts/validate.py <源稿.md>` — 查字段、图、字符集、AI 腔
2. `scripts/build.py <源稿.md>` — 出 HTML 和 payload，不联网；生成后先看一眼 `summary.html`
3. `scripts/publish.py <payload.json>` — 登录、传图、提交、回读核验；加 `--dry-run` 只看不提交

## 登录（先说清楚）

系统没有 API，登录就是它的登录表单：

- `GET /ginn/login.php` 拿 `PHPSESSID`
- `POST /ginn/login.php`，字段 `js_autodetect_results=0`、`user_id`、`password`、`login`（按钮值「登  录」，中间两个空格）
- 全部字段按 **GBK** 编码后 percent-encode，`Content-Type: application/x-www-form-urlencoded`
- 成功标志：返回页含「登陆成功」，随后跳 `index.php`；失败则回登录页

账号不写在技能里，从环境变量或工作区 `.ginn.env` 读：

```ini
GINN_USER=你的账号
GINN_PASSWORD=你的密码
GINN_BASE=http://192.168.1.3/ginn/   # 可选，默认就是这个
```

`scripts/ginn_client.py` 已封装登录、列表、保存、传图。**别让用户把密码贴进对话**；让他写 `.ginn.env`，并把该文件加进 `.gitignore`。

协议细节和踩过的坑见 [references/ginn-internals.md](references/ginn-internals.md)。

## 源稿格式

一份 Markdown，YAML 头 + `##` 分节，图用相对路径、图注写在 `alt` 里。完整约定和理由见 [references/format.md](references/format.md)，可照抄的例子见 [references/example-2026-01.md](references/example-2026-01.md)（内容取自 DEMMS 参数问答智能体的功能，不含个人经历和数据）。

最小骨架：

```markdown
---
name: 张三
period: 2026-03
window: 2026-03-02 ~ 2026-03-27
key_work: DEMMS 参数问答智能体            # 5-40 字，系统硬限制
draft: true
---

# 2026 年 3 月工作总结

引子一段：本时段做了哪几条线。

## 工作线一

做什么：一段话。
结果：数字写在句子里。
![图注写在 alt 里](references/assets/interfaces.png)

局限：一段。
下一步：一段。

## 下月计划

1. 第一条
2. 第二条
```

## 编号与口径

- **图和表都从 1 开始、按全文出现顺序编号**：图 1..N、表 1..M，两条序列各自独立。源稿里不写「图 7」「表 3」这种号，也不沿用原报告里的 Fig. 编号——构建器自己数。
- **下月计划只写自己的工作计划**。系统那一栏叫「下月工作计划及意见建议」，但意见建议不要写，也不要替组里提要求、排活动；校验器会拦。

## 字段映射

| 源稿 | 系统 | 说明 |
|---|---|---|
| `period` | `year_month` | 形如 `2026-03`；与列表中那一行对应 |
| `key_work` | `key_work` | 「研究方向/分工」，5–40 字，超了系统前端会拦 |
| 正文各 `##` 节 | `month_summary` | 转成 `<h3>` + 段落 + 居中图 |
| `## 下月计划` | `next_month_plan` | 单独字段，正文不重复；只写工作计划，不写意见建议 |
| `![图注](references/assets/interfaces.png)` | 编辑器内嵌图 | 发布器压缩后上传，替换成站点 URL |

提交后系统会跳「提示信息」页再回列表；当月记录的 `serial` 从列表页解析，新建时先以 `serial=-1` 提交，回列表再取真实 `serial` 供后续更新。

## 去 AI 腔

写和改正文时按 [references/humanize-zh.md](references/humanize-zh.md) 的清单过一遍。最常犯的十条：

1. 删掉「本月概览」「数字速览」这类把数字再列一遍的块
2. 删掉「不仅……更是」「不是 X，而是 Y」式的假对比
3. 删掉格言式收尾（「这为一阶机制」这类判断要写成具体结论）
4. 数字写进句子，不要全塞进表格；表格数据必须保留，只是摊平成叙述
5. 不加粗关键词、不加 emoji、不用破折号连接
6. 句首不要「随着……的发展」「在当前……背景下」
7. 「进行测试」→「测试」，「进行了优化」→「优化了」
8. 长短句照实写，不为节奏强拆或强合
9. 保留限定词：可能、尚未、仅在……下、不超过，别改写成确定结论
10. 不补原文没有的数字、人名、日期、因果

图和表的编号不要手写，交给构建器；改稿后重新 build 就会重排。

清单是检查线索，不是词表；没问题的句子不要动。改写只动表达，不动事实、口径和局限。

## 坑（都已封装，改脚本前先看）

- 所有中文必须 GBK 可编码；`⁻`、`³`、`²` 这类字符 GBK 没有，用 `^3` 写，构建时转 `<sup>`
- 不要用 shell 拼接表单体：`&` 在部分环境下会被吞成空格，提交后静默不保存
- `left_menu.php` 返回 HTTP 500 但正文正常，忽略
- 保存成功是「提示信息」跳转页不是 302；页面重渲染空白表单＝没保存成功
- UEditor 上传接口不做压缩，原图 4 MB 会照原样存，先在本地压到 1100 px
- 图片 `src` 用站点绝对路径 `/ginn/upload/image/YYYYMM/xxx.png`，页面在 `/ginn/` 下可直接引用

## 边界

- 只服务 ginn；换系统要改 `ginn_client.py`，不要把别的站点逻辑塞进来
- 评审（评阅人建议）不在本技能范围，那是导师/组长在详情页做的
- `draft: true` 时不要发布；发布前把 `draft` 改 `false` 并确认 `key_work` 与正文一致
