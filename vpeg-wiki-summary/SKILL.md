---
name: vpeg-wiki-summary
description: 内网 VPEg WiKi（http://172.16.1.34）的月报读写：查板块与文档、读某人的总结和附件正文、写评价或回复导师同学、把 Markdown 月报新建/更新到当月板块、上传 pptx/ppsx 附件和正文插图；支持多账号，默认操作配置里的默认账号，需要时用 --as 切到别人（读、写、改、查都能）。正文还能嵌交互内容：ECharts 图表、GIF 动图、GLB 3D 模型、LaTeX 公式、GenUI 组件、调内网 agent（references/rich-content.md，属利用站点不过滤 HTML 的缺陷，只限自己的文档）；也能自己部署 agent、接大模型做意图解析，把 wiki 当交互前端（references/agent-and-llm.md）。给月报做带旁白的自播放 ppsx 时按 references/narrated-ppt.md 走。触发词：VPEg、viwiki、172.16.1.34、月报、月度总结、组会总结、回复评价、把总结发到 wiki、wiki 上我的12月总结、用某某的账号、带录音的月报、wiki 里放交互图/3D/公式/GenUI、wiki 接 agent、部署 agent、调大模型。只要提到在这套内网 wiki 上读、写、回复月报，或要切换账号操作，就用这个技能，哪怕没说「wiki」两个字。若用户说的是 192.168.1.3/ginn/ 那套 PHP 月报系统，那走 ipe-monthly-summary，不是这里。
---

# VPEg WiKi 月报

只管一个系统：内网 **VPEg WiKi**（`http://172.16.1.34`）。它是课题组的月报站，每月一个板块（`总结 / 2026年12月`），每人一篇文档：正文是 Markdown（多数人留空），成果通常以 pptx/ppsx 附件挂上去；导师和同学在文档下写评价，作者逐条回复。

站是 Express 应用，UTF-8，**没有 API**，只有表单。登录不在本站，走实验室统一身份认证。

一次完整流程：

1. `python scripts/vpeg.py check` — 登录，打印板块和当月是否还能投稿
2. 读：`show <slug|标题片段>` 看正文/附件/评价；`md <附件id>` 看 pptx 转出的正文
3. 写：先 `--dry-run` 看要发什么，再去掉它真提交，最后回读核验

查、读、写、改都用同一套命令，加 `--as <账号>` 就换人操作：

| 要做的事 | 命令 |
|---|---|
| 查：有哪些月份、谁能投稿、我的文档在哪 | `check`、`boards`、`ls <section>`、`find <关键词>` |
| 读：正文、附件转出的 Markdown、评价 | `show <slug>`、`md <附件id>` |
| 写：发评价 / 回复 / 新建 / 传附件 / 插图 | `comment`、`new`、`upload`、`upload-image` |
| 写：传 js/glb 这类正文资产（按 PNG 存） | `rich-upload`（见 references/rich-content.md） |
| 改：改正文、删自己的评价、删附件 | `update`、`delete-comment`、`delete-attachment` |
| 改：空间文档可见性 | `space-visibility <doc> --visibility private\|guests\|public` |

## 登录

本站的「本地登录」对普通账号已关闭，提交了会回 `该账号请使用「统一身份认证」登录`。走认证：

- `POST https://172.16.1.34/api/auth/login`，JSON `{"username": …, "password": …}`，返回 `{"user": …}`
- `GET https://172.16.1.34/subsystem/viwiki`，302 到 `http://172.16.1.34/sso/login?ticket=…`，本站种下 `connect.sid`
- 成功标志：`GET /` 里出现 `退出`（游客视图没有）

认证站的 cookie 是 `sid`（Secure，只走 https），本站是 `connect.sid`（走 http），同一个 jar 里并存，别手动拆。https 是自签证书，客户端已关掉校验。

账号不写在技能里，从环境变量或工作区 `.vpeg.env` 读。**一个账号一节，节名就是登录名**，默认用 `VPEG_PROFILE` 指的那个：

```ini
VPEG_WIKI=http://172.16.1.34
VPEG_SSO=https://172.16.1.34
VPEG_PROFILE=zhanghaolei20      # 默认账号，不写就用 default 或唯一那个

[zhanghaolei20]
password=……

[lisi]
password=……
```

不带方括号的 `VPEG_USER` + `VPEG_PASSWORD` 仍然可用，算作 `default` 账号。每个账号的会话 cookie 缓存在系统临时目录，一天内复用，不重复走 SSO。

```bash
python scripts/vpeg.py users              # 配了哪些账号、谁是默认
python scripts/vpeg.py --as lisi show X   # 以 lisi 的身份读
```

**多账号的边界**（重要，不是因为技术限制，是因为署名）：写操作会以那个人的名义公开发布。用别人的账号读写前，先确认他本人在这个会话里授权过；替别人发评价/回复/月报，内容必须他看过。密码**别贴进对话**，让他写 `.vpeg.env`，并把该文件加进 `.gitignore`。

服务器端也拦着：只能改自己提交的文档（管理员除外），所以「用 A 改 B 的月报」不会成功，别试。

协议细节、HTML 片段、验证记录见 [references/vpeg-internals.md](references/vpeg-internals.md)。

## 板块与月份

板块 id 每月新增、会变，**别写死**：`vpeg.py check` 从首页左侧栏解析 `?section=<id>`，当月板块名形如 `2026年12月`。

月报板块由管理员按时关闭。关掉后页面右上出现灰色「禁止投稿」，`new` 会被拒；此时仍可改自己那篇、传附件、写评价。动手前先跑 `check` 看状态，别猜。

文档地址是 `/wiki/<slug>`，slug 由标题生成（小写、空格和全角括号去掉、重名加 `-2`/`-3`）。命令里可以直接写标题片段，客户端会去搜；命中多篇会报错让你写全。

## 月报怎么写

标题只写研究工作名，不带月份和姓名（月份由板块体现，姓名由作者体现）。正文用 Markdown：

```markdown
## 气力输送段的颗粒运动

两段话：做什么、看到什么。数字写进句子，别堆表。
喉部通过时间跨 0.9 s，说明存在明显返混。

![45 根轨迹的通过时间分布](IMAGE_URL)
```

- 图的编号、表题**不要手写**，交给正文顺序；图注写在 `alt` 里
- 图先 `upload-image`（`/vditor/upload`）拿到 `/uploads/users/<id>/images/<uuid>.png`，再写进正文；**图片不能当附件传**
- 附件是成果载体：pptx/ppsx/pdf 放上去，系统会转出 `/markdown/<id>` 预览，别人不用下载就能读
- 大图先压到 1100 px 宽再传
- 下月计划只写自己的工作，不替组里提要求

完整源稿约定和去 AI 腔清单见 [references/format.md](references/format.md)。

## 正文里的富内容（交互图 / 3D / 公式 / GenUI / 接 agent）

站点的 Markdown 渲染**不过滤原始 HTML**，页面也没有 CSP，所以正文里可以直接写 `<script>`；`/vditor/upload` 又只按 Content-Type 判类型、不校验内容。两条合起来，ECharts、three.js、GLB 模型、MathJax 都能当「图片」传上去，页面运行时取回来执行。完整配方、模板代码和验证脚本见 [references/rich-content.md](references/rich-content.md)。

| 想放什么 | 怎么放 | 代价 |
|---|---|---|
| 动图 | `upload-image` 传 GIF，页面里直接动 | 体积 |
| ECharts 交互图 | 库 `rich-upload`，正文 `fetch` + 间接 `eval` | 约 1 MB 脚本 |
| 3D（GLB） | 模型 `rich-upload`，three.js r147 经典脚本 | 首屏 7 MB 级 |
| LaTeX | MathJax `tex-svg`（SVG 输出，不依赖字体） | 约 2 MB |
| GenUI | 正文放 JSON spec + 渲染器映射组件 | 组件库要自己写 |
| 内网 agent | `fetch` 跨域接口，结构化结果映射组件 | 服务必须常驻 |

铁律：

1. **只在自己的文档/空间里用**。这是站点的 XSS 缺陷，不是功能；别往别人的页面塞脚本。
2. 资产一律走 `python scripts/vpeg.py rich-upload <文件> --verify`，传完回读核对字节数。
3. 浏览器端用**经典脚本 + 间接 eval**（`(0, eval)(text)`）；ES module 会因 `image/png` 的 MIME 被浏览器拒绝。
4. 改这类正文用 `update` 整篇覆盖，别在 Vditor 里手改——大段 HTML 会让编辑器卡死。
5. 正式月报只放 GIF/静图 + 链接；整页交互留给「我的空间」或技术&技巧板块。
6. 上传的资产是永久孤儿文件，删文档不会删 `/uploads/` 下的内容。

验证不能只看 HTTP 200：用无头浏览器带登录 cookie 打开 `/wiki/<slug>`，断言 `window.__*Ready`、元素数量，点一次交互，确认控制台无报错（脚本样例见 references/rich-content.md）。

想把「活的后端」接进来——自己部署一个 HTTP agent、让它调用大模型做意图解析、再把结构化结果渲染成组件——部署方式、CORS、常驻、模型选型和排错见 [references/agent-and-llm.md](references/agent-and-llm.md)。要点：规则优先、模型兜底、`meta.intent_source` 标出来源；key 只放 agent 的 `.env`，页面和仓库里都不能有。

页面本身还能当普通网页用：**iframe 嵌别的内网服务**（工作台整页收进来）、**WebAudio 合成音效**、**Canvas 画板 + 导出 PNG**、**Blob 下载 CSV/JSON**、**localStorage 记住偏好**——都不需要上传任何文件。能力清单、代码片段和验收方式见 [references/wiki-capabilities.md](references/wiki-capabilities.md)。注意 `navigator.clipboard` 在 http 下不可用（用 `execCommand` 兜底），Service Worker/通知需要 https。

## 带旁白的 ppsx

月报常要「双击就能自己讲完」的稿子。生成规则走 `ppt-narration-tts` 技能（备注→口播稿→edge-tts 合成→嵌音频+计时→真实放映验证），本技能只管最后上传和放映核验。接到 wiki 上的四条规矩、默认音色参数、三个必踩的坑见 [references/narrated-ppt.md](references/narrated-ppt.md)。

## 评价与回复

评价区在文档页下方。`show` 会把每条评价的 `#id` 打出来，回复时把它当 `--parent`：

```bash
python scripts/vpeg.py comment <slug> -m "回复内容" --parent 718
```

- 回复会渲染成缩进的「【你的名字】：」，作者带「作者」标记，和一级评价不是一个块（解析要认两种）
- 删评价：`/comments/<id>/delete`。删一级会连带删掉它下面的回复，**而且这时服务端仍回 404**——所以客户端删完会回文档核一遍，别只看状态码
- 评价是公开的，署名是用户本人：内容必须是他自己的话。软件名、算例在哪台集群跑、实验做没做、验证到哪一步，这些技能不知道，**要么问用户，要么不写**

## 字段映射

| 想写的东西 | 系统里的位置 | 接口 |
|---|---|---|
| 月报正文 | 文档 Markdown | `POST /wiki/<slug>/edit`，字段 `title`、`content` |
| 新建当月月报 | 当月板块下的一篇文档 | `POST /wiki/new`，字段 `section_id`、`title`、`content` |
| 附件（pptx/pdf） | 文档附件区 | `POST /wiki/<slug>/attachments`，multipart `file` |
| 正文插图 | Markdown 里的 `![](/uploads/...)` | `POST /vditor/upload`，multipart `file[]` |
| 评价 | 文档评价区 | `POST /wiki/<slug>/comments`，字段 `content` |
| 回复 | 某条评价下面 | 同上，加 `parent_id=<评价id>` |

## 坑（都已封装，改脚本前先看）

- 附件**按 Content-Type 判类型**，不看扩展名：发 `application/octet-stream` 会 500「不支持的文件类型」。客户端按扩展名猜 MIME
- 「我的空间」的文档附件只收在 `/space/<slug>/attachments`，打到 `/wiki/...` 也是 500；而且空间文档的附件删不掉（板块文档才有删除按钮）
- 新建后站点不一定跳文档页（有时回 `/space` 或列表），所以建完按标题回列表认领
- 删一级评价返回 404 但确实删了，且连带删回复
- 会话大约一天过期；所有读命令遇到 401 都是在提示重新 login
- 会话按账号缓存在系统临时目录（`vpeg-sessions/<账号>.lwp`）；换号不会串，但同一台机器的其他进程能读到 cookie，公用机器上用完可以删掉
- 附件和插图是两条路：`upload` 传成果文件，`upload-image` 传正文插图；拿图片当附件会 500，拿 pptx 当插图没意义
- 评价/回复是纯文本，换行不保留：多段内容发上去会显示成一整段，分段靠句号；长文用 `--message-file` 传，别塞命令行
- 一级评价块里嵌着作者的回复块，删除表单属于回复；解析 id 时一级要优先认回复表单的 `parent_id`，否则会拿到别人回复的 id
- 上传口按 Content-Type + 文件名扩展名放行、不校验内容：js/glb 以 `image/png`、`.png` 文件名能存（`rich-upload` 自动补后缀）；扩展名不在 png/jpg/gif/webp/bmp 里会回「不支持图片文件」；附件反而按 MIME 白名单，`.html`/`.glb` 会 500
- 原始 HTML 不过滤会让 `<script>` 执行（站点没有 CSP），这是缺陷不是能力；只在自有文档用，别碰别人的页面
- MathJax 必须 `await MathJax.startup.promise` 之后再 `typesetPromise`，否则报 `typesetPromise is not a function`
- 长正文（几万字符 + 大段 HTML）在 Vditor 里打开很卡；改内容走 `update` 接口，别让用户手改
- 空间文档的 `public` 不是全站公开：页面标签写的是「关注了你的人可以打开」；匿名和未关注的人仍是 403。要全站可读，得放进板块（板块文档匿名可读）
- 板块文档学生账号删不掉：`POST /wiki/<slug>/delete` 回 403，编辑页也没有删除按钮；改标题也不会改 slug，想换 URL 只能请管理员删掉重建
- agent 进程跟着终端/DSH 会话一起退出，页面会变成「调用失败」；要长期可用，用计划任务或 NSSM 服务（见 references/agent-and-llm.md）
- 嵌内网服务前先看对方响应头：`X-Frame-Options` 或 CSP `frame-ancestors` 会直接挡住 iframe（156 的 8091/8092 没有这些头，所以能嵌）
- 无头浏览器截图前先停 `requestAnimationFrame`（`page.evaluate("window.requestAnimationFrame = function(){ return 0; }")`），否则 `screenshot` 会等动画超时
- Windows 控制台默认 GBK，中文会乱码：先 `chcp 65001`，并设 `PYTHONIOENCODING=utf-8`
- 用系统 `python` 起不来时（Store 别名会 exit 9009），用 DSH 自带解释器跑脚本

## 边界

- 只服务 VPEg WiKi；换成别的站要改 `vpeg_client.py`，不要把 ginn/ipe 的 GBK 逻辑塞进来
- 评分（★★★★★）和权限设置（可编辑组/访客）不在本技能范围，需要时在浏览器里点
- 写之前 `--dry-run`，写完回读；不要在没回读的情况下跟用户说「已经提交成功」
- 用户名下的公开发言（评价、回复）默认要用户确认内容再发；他明确说「直接发」再发
- 多账号默认只用默认账号做事；换号是"替那个人操作"，不是"绕过权限"。没有他本人授权就别用他的号写
- 富内容（脚本/3D/公式/GenUI）只放进本人文档；替别人发带脚本的内容，内容必须他本人看过并同意
