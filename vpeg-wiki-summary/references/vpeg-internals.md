# VPEg WiKi 内部协议

只记 `http://172.16.1.34` 这一套。改 `vpeg_client.py` 前先读这里，别按 ginn 那套 GBK 经验套。

## 站点形态

- 前台：Express（`X-Powered-By: Express`），HTML 模板，UTF-8，无 JSON API，路径上直接用中文 slug
- 认证：同机 443 上的一个 SPA + FastAPI（`/api/...`），`Server: nginx/1.24.0 (Ubuntu)`
- 两套服务同域名不同端口：`http://` 是 wiki，`https://` 是认证门户。cookie 不分端口，靠域匹配

## 登录时序（已实测）

```
POST https://172.16.1.34/api/auth/login   {"username","password"}   -> 200 {"user":{...}}
GET  https://172.16.1.34/subsystem/viwiki                          -> 302 /sso/login?ticket=<JWT>
所跟随后落地 http://172.16.1.34/                                   -> 200，页面含「退出」
```

- `sid`（Secure，HttpOnly）由认证站种；`connect.sid`（非 Secure）由本站种。两个都在同一个 jar 里
- ticket 是 RS256 JWT，`exp` 只给 60 秒，所以 `/subsystem/viwiki` 和落地请求要连着做，别中间歇
- 本站「本地登录」`POST /login` 对普通账号 403 + `该账号请使用「统一身份认证」登录，本站不再单独维护密码`
- 未登录时 `GET /` 返回 `401 {"error":"请先登录"}`；单篇 `/wiki/<slug>` 和 `/markdown/<id>` 匿名可读

## 多账号与会话缓存

`.vpeg.env` 用 `[账号]` 分节，节名即登录名；`VPEG_PROFILE` 决定默认用谁。不带节的 `VPEG_USER`/`VPEG_PASSWORD` 仍算 `default`。

每个账号的 cookie 存成 `%TEMP%\vpeg-sessions\<账号>.lwp`（`LWPCookieJar` 格式），`login()` 先试着拿它打 `GET /`，页面里有「退出」就直接复用，不再走 SSO；换号各有各的文件，不会串。缓存文件是明文的，公用机器上要注意。

服务端有两处硬边界，跟客户端怎么写无关：只能改自己提交的文档（管理员除外），评分/权限设置只有页面上的按钮。

## 页面与接口

| 用途 | 请求 |
|---|---|
| 首页（板块栏、文档流） | `GET /`，板块链接 `?section=<id>`，翻页 `?section=<id>&page=<n>` |
| 板块状态 | `GET /?section=<id>`；关闭时含 `禁止投稿` 且标题属性里有 `已关闭更新` |
| 我的文档 / 我的空间 | `GET /my`、`GET /space`、`GET /space/following` |
| 文档 | `GET /wiki/<slug>`（中文路径要 percent-encode） |
| 编辑页（含源稿） | `GET /wiki/<slug>/edit`，源稿在 `<textarea id="content-hidden" name="content">` |
| 空间文档编辑页 | `GET /space/<slug>/edit`，源稿在 `<textarea name="content">` |
| 历史版本 | `GET /wiki/<slug>/history`，版本号 + 回滚按钮 |
| 附件转 Markdown | `GET /markdown/<attachment_id>` |
| 附件在线放映/浏览 | `GET /ppt/<attachment_id>` |
| 附件下载 | `GET /attachments/<attachment_id>/download` |
| 新建（板块） | `POST /wiki/new`：`section_id`、`title`、`content` |
| 新建（空间） | `POST /space/new`：`title`、`content`、`visibility`(private/guests/public)、`guests[]` |
| 保存正文 | `POST /wiki/<slug>/edit`：`title`、`content`（整篇覆盖，Markdown） |
| 传附件 | `POST /wiki/<slug>/attachments` multipart `file`；空间文档用 `POST /space/<slug>/attachments` |
| 删附件 | `POST /attachments/<id>/delete`（板块文档的编辑页才有这个按钮） |
| 插图 | `POST /vditor/upload` multipart `file[]`（字段名带方括号），回 `data.succMap` |
| 发评价 | `POST /wiki/<slug>/comments`：`content` |
| 回复评价 | 同上加 `parent_id=<评价id>` |
| 删评价 | `POST /comments/<id>/delete` |
| 权限 | `POST /wiki/<slug>/permissions`：`level`(edit/comment/view) + `user_id` |
| 退出 | `POST /logout` |

所有表单都是 `application/x-www-form-urlencoded` + UTF-8，没有 CSRF token，没有必须带的 Referer。

## 关键 HTML

文档页头部（标题 + 板块徽标 + 作者行）：

```html
<div class="card-body wiki-content">
  <h1 class="card-title mb-2" ...>标题 <span class="badge ..."><i class="bi bi-collection"></i> 2026年12月</span></h1>
  <div class="d-flex justify-content-between align-items-baseline mb-3">
    <span></span>
    <small class="text-muted text-nowrap">
      <i class="bi bi-person"></i> 张浩磊 · <i class="bi bi-clock"></i> 2026/12/1
    </small>
  </div>
  ...正文（服务端渲染的 HTML）...
```

一级评价与作者回复是两种块，解析要认两个类：

```html
<div class="d-flex mb-2 border-top pt-2">          <!-- 一级：<strong>姓名</strong> -->
  ...<p class="mb-1 me-3">问题正文</p>...
  <form action="/wiki/<slug>/comments" method="POST" id="reply-form-718">
    <input type="hidden" name="parent_id" value="718">
<div class="d-flex mt-1 ms-3 ps-3 border-start">   <!-- 回复：<strong>【姓名】：</strong> -->
  ...<p class="mb-1 me-3"><strong>【张浩磊】：</strong><span class="badge bg-primary">作者</span> 回复正文</p>
```

评价 id 从块里的 `/comments/<id>/delete` 取最稳——一级块里有 `reply-form-<id>` 和删除表单，回复块只有删除表单。

列表行：

```html
<tr><td><a href="/wiki/<slug>">标题</a></td><td>作者</td>
<td><small class="text-muted">2026/12/1</small></td>
<td><span class="badge ...">2026年12月</span></td><td class="text-center">3</td></tr>
```

## 实测记录（2026-12-15，账号 zhanghaolei20）

在「我的空间」里端到端跑过并清理干净：新建 → 读（h2/表格都渲染）→ 取源稿（与提交的 Markdown 逐字相等）→ 更新 → 插图（`/vditor/upload` 回 `/uploads/users/59/images/<uuid>.png`，正文里 `<img>` 正常）→ 传 pptx（302 到编辑页，附件 id 可查）→ 发评价 → 回复（缩进块、`【姓名】：`）→ 删评价（含连带删回复返回 404 的情形）→ 删空间文档。

没实测、只按页面结构实现的：

- `POST /wiki/new?section=<id>` 的成功跳转目标（空间新建跳 `/space`，板块新建按 `res.redirect` 习惯应是 `/wiki/<slug>`，客户端已加按标题认领兜底）
- 板块关闭后新建的拒绝形态（预期 4xx 或重渲染表单；客户端把 ≥400 当失败）
- `POST /attachments/<id>/delete` 对板块文档的行为（空间文档打这里 500）

## 消息与状态码

| 现象 | 含义 |
|---|---|
| 403 + `该账号请使用「统一身份认证」登录` | 用了本地登录表单，改走 SSO |
| 401 + `{"error":"请先登录"}` | 会话没有/过期 |
| 500 + `不支持的文件类型: image/png` | 附件按 MIME 判类型，图片只能走 `/vditor/upload` |
| 404 + `评论不存在` | 评价 id 不对；删一级评价时也可能是删成功了 |
| 404 + `附件不存在` | 附件 id 不对，或拿空间文档的附件打板块文档的删除接口 |

## 控制台坑

Windows 下 PowerShell 默认 GBK，脚本输出 UTF-8 会乱码：`chcp 65001` + `[Console]::OutputEncoding = [Text.Encoding]::UTF8` + `PYTHONIOENCODING=utf-8`。系统 `python` 若被 Store 别名占用会 `exit 9009`，换成 DSH 自带解释器（`load_workspace_dependencies` 返回的路径）。
